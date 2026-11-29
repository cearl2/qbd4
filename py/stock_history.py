import json
import yfinance as yf
import pandas as pd
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path


DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "stock_data.db"
PRICE_SCALE = 10_000


def get_stock_data(
        ticker: str,
        period: str,
        interval: str = "1d"
        ) -> pd.DataFrame:
    stock = yf.Ticker(ticker)
    df = stock.history(period, interval, auto_adjust=False)

    return df


def _scaled_price(value, field_name: str, optional: bool = False) -> int | None:
    if value is None and optional:
        return None
    try:
        price = Decimal(str(value))
    except (InvalidOperation, ValueError) as error:
        raise ValueError(f"{field_name} must be a numeric price") from error

    if not price.is_finite():
        if optional:
            return None
        raise ValueError(f"{field_name} must be a finite price")

    return int(
        (price * PRICE_SCALE).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    )


def _action_value(value, field_name: str) -> Decimal | None:
    try:
        action_value = Decimal(str(value))
    except (InvalidOperation, ValueError) as error:
        raise ValueError(f"{field_name} must be numeric") from error

    if not action_value.is_finite():
        return None
    return action_value


def create_stock_ohlcv_raw_table(connection: sqlite3.Connection) -> None:
    connection.execute("""
        CREATE TABLE IF NOT EXISTS stock_ohlcv_raw (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticker TEXT NOT NULL,
            date TEXT NOT NULL,
            open INTEGER NOT NULL,
            high INTEGER NOT NULL,
            low INTEGER NOT NULL,
            close INTEGER NOT NULL,
            adj_close INTEGER,
            volume INTEGER NOT NULL,
            pulled_at TEXT NOT NULL,
            UNIQUE (ticker, date)
        )
    """)


def create_stock_corporate_actions_table(
        connection: sqlite3.Connection
) -> None:
    connection.execute("""
        CREATE TABLE IF NOT EXISTS stock_corporate_actions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticker TEXT NOT NULL,
            date TEXT NOT NULL,
            action_type TEXT NOT NULL
                CHECK (action_type IN ('DIVIDEND', 'SPLIT')),
            value REAL NOT NULL,
            pulled_at TEXT NOT NULL,
            UNIQUE (ticker, date, action_type)
        )
    """)

def create_yfinance_data_dump_table(connection: sqlite3.Connection) -> None:
    connection.execute("""
        CREATE TABLE IF NOT EXISTS yfinance_data_dump (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            request TEXT NOT NULL,
            raw TEXT NOT NULL
        )
    """)


def create_tables(db_path: str | Path = DEFAULT_DB_PATH) -> None:
    with closing(sqlite3.connect(db_path)) as connection:
        with connection:
            create_stock_ohlcv_raw_table(connection)
            create_stock_corporate_actions_table(connection)
            create_yfinance_data_dump_table(connection)


def dump_yfinance_history(
        data: pd.DataFrame,
        request_parameters: dict[str, object],
        connection: sqlite3.Connection
) -> int:
    """Store the yfinance response and request parameters as JSON text."""
    request_json = json.dumps(request_parameters, default=str)
    raw_json = data.to_json(orient="table", date_format="iso")
    timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")

    with connection:
        create_yfinance_data_dump_table(connection)
        cursor = connection.execute("""
            INSERT INTO yfinance_data_dump (timestamp, request, raw)
            VALUES (?, ?, ?)
        """, (timestamp, request_json, raw_json))

    if cursor.lastrowid is None:
        raise sqlite3.DatabaseError("Failed to retrieve yfinance dump row id")
    return cursor.lastrowid


def update_stock_data(
        ticker: str,
        period: str,
        interval: str = "1d",
        db_path: str | Path = DEFAULT_DB_PATH
) -> tuple[int, int]:
    data = get_stock_data(ticker, period, interval)
    with closing(sqlite3.connect(db_path)) as connection:
        dump_yfinance_history(
            data,
            {
                "ticker": ticker,
                "period": period,
                "interval": interval,
                "auto_adjust": False,
            },
            connection,
        )
        return ingest_stock_data(ticker, data, connection)


def ingest_stock_data(
        ticker: str,
        data: pd.DataFrame,
        connection: sqlite3.Connection
) -> tuple[int, int]:
    """Upsert fetched history and return the OHLCV and action row counts."""
    pulled_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    ohlcv_rows = []
    action_rows = []

    for row_date, row in data.iterrows():
        if not hasattr(row_date, "isoformat"):
            raise ValueError(f"Invalid date in history for {ticker}: {row_date!r}")
        date_text = row_date.isoformat()

        volume = Decimal(str(row["Volume"]))
        if not volume.is_finite() or volume < 0 or volume != volume.to_integral_value():
            raise ValueError(f"Invalid volume for {ticker} on {date_text}")

        ohlcv_rows.append((
            ticker,
            date_text,
            _scaled_price(row["Open"], "Open"),
            _scaled_price(row["High"], "High"),
            _scaled_price(row["Low"], "Low"),
            _scaled_price(row["Close"], "Close"),
            _scaled_price(row.get("Adj Close"), "Adj Close", optional=True),
            int(volume),
            pulled_at,
        ))

        for column, action_type in (
                ("Dividends", "DIVIDEND"),
                ("Stock Splits", "SPLIT")):
            action_value = _action_value(row.get(column, 0), column)
            if action_value is not None and action_value > 0:
                action_rows.append((
                    ticker,
                    date_text,
                    action_type,
                    float(action_value),
                    pulled_at,
                ))

    with connection:
        create_stock_ohlcv_raw_table(connection)
        create_stock_corporate_actions_table(connection)
        connection.executemany("""
            INSERT INTO stock_ohlcv_raw (
                ticker, date, open, high, low, close, adj_close, volume, pulled_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(ticker, date) DO UPDATE SET
                open = excluded.open,
                high = excluded.high,
                low = excluded.low,
                close = excluded.close,
                adj_close = excluded.adj_close,
                volume = excluded.volume,
                pulled_at = excluded.pulled_at
        """, ohlcv_rows)
        connection.executemany("""
            INSERT INTO stock_corporate_actions (
                ticker, date, action_type, value, pulled_at
            ) VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(ticker, date, action_type) DO UPDATE SET
                value = excluded.value,
                pulled_at = excluded.pulled_at
        """, action_rows)

    return len(ohlcv_rows), len(action_rows)


def get_tickers_by_id_range(
        connection: sqlite3.Connection,
        stock_start_id: int,
        stock_end_id: int
):
    cursor = connection.execute("""
        SELECT ticker_id, symbol
        FROM tickers
        WHERE ticker_id >= ? AND ticker_id < ?
        ORDER BY ticker_id
    """, (stock_start_id, stock_end_id))

    return cursor.fetchall()


def update_stock_data(
        connection: sqlite3.Connection,
        stock_start_id: int,
        stock_end_id: int,
        period: str,
        interval: str = "1d"
) -> None:
    """Update tickers with IDs in [stock_start_id, stock_end_id)."""
    if stock_start_id < 0 or stock_end_id <= stock_start_id:
        raise ValueError("Expected 0 <= stock_start_id < stock_end_id")

    tickers = get_tickers_by_id_range(
        connection,
        stock_start_id,
        stock_end_id,
    )

    for ticker_id, symbol in tickers:

        print(f"Updating {symbol} and ID{ticker_id}")
        data = get_stock_data(symbol, period, interval)
        dump_yfinance_history(
            data,
            {
                "ticker": symbol,
                "period": period,
                "interval": interval,
                "auto_adjust": False,
            },
            connection,
        )
        ingest_stock_data(symbol, data, connection)

if __name__ == "__main__":
#    create_tables()
    update_stock_data(connection=sqlite3.connect(DEFAULT_DB_PATH),
                        #stock_start_id=872,
                        #stock_start_id=6392,
                        #stock_start_id=6820,
                        #stock_start_id=6964,
                        #stock_start_id=7155,
                        #stock_start_id=7171,
                        #stock_start_id=7291,
                        #stock_start_id=7374,
                        #stock_start_id=7990,
                        #stock_start_id=8318,
                        #stock_start_id=8326,
                        #stock_start_id=8501,
                        #stock_start_id=8503,
                        #stock_start_id=8604,
                        #stock_start_id=8700,
                        #stock_start_id=9041,
                        stock_start_id=9090,
                        stock_end_id=9200,
                        period="10y"
                        )