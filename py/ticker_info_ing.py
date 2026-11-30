"""
Ingest raw ticker information from ticker_info_raw into the tickers table.
"""

import json
import sqlite3
import pandas as pd
from pathlib import Path

DATA_PATH = Path(__file__).resolve().parent.parent / "test.db"
DEFAULT_CSV_PATH = Path(__file__).resolve().parent.parent / "excel" / "test.csv"





def connect_database(db_path: str = str(DATA_PATH)) -> sqlite3.Connection:
    """Open the database and enable foreign-key constraints."""
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def create_tickers_table(conn: sqlite3.Connection) -> None:
    """Create the ticker master table if it does not exist."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS tickers (
            ticker_id INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol TEXT NOT NULL UNIQUE,
            company_name TEXT,
            exchange TEXT,
            currency TEXT,
            sector TEXT,
            industry TEXT
        )
        """
    )

def query_ticker_info(ticker: str, db_path: str = str(DATA_PATH)) -> pd.DataFrame:
    """Return the latest selected company details for a ticker as a DataFrame."""
    query = """
        SELECT
            json_extract(raw_data, '$.symbol') AS symbol,
            json_extract(raw_data, '$.longName') AS longName,
            json_extract(raw_data, '$.fullExchangeName') AS fullExchangeName,
            json_extract(raw_data, '$.currency') AS currency,
            json_extract(raw_data, '$.sector') AS sector,
            json_extract(raw_data, '$.industry') AS industry
        FROM ticker_info_raw
        WHERE ticker = ?
        ORDER BY timestamp DESC
        LIMIT 1
    """

    conn = connect_database(db_path)
    try:
        return pd.read_sql_query(query, conn, params=(ticker,))
    except Exception as e:
        raise RuntimeError(f"Error querying ticker info for {ticker!r}: {e}") from e

def add_ticker(ticker: str, db_path: str = "test.db") -> None:
    """Add or update a ticker using the latest stored company details."""
    ticker_info = query_ticker_info(ticker, db_path)
    if ticker_info.empty:
        raise LookupError(f"No stored information found for ticker {ticker!r}")

    row = ticker_info.iloc[0]
    symbol = row["symbol"]
    values = (
        ticker if pd.isna(symbol) else symbol,
        *(
            None if pd.isna(row[column]) else row[column]
            for column in ("longName", "fullExchangeName", "currency", "sector", "industry")
        ),
    )

    conn = connect_database(db_path)
    try:
        create_tickers_table(conn)
        conn.execute(
            """
            INSERT INTO tickers (
                symbol, company_name, exchange, currency, sector, industry
            )
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(symbol) DO UPDATE SET
                company_name = excluded.company_name,
                exchange = excluded.exchange,
                currency = excluded.currency,
                sector = excluded.sector,
                industry = excluded.industry
            """,
            values,
        )
        conn.commit()
    except Exception as e:
        raise RuntimeError(f"Error adding/updating ticker {ticker!r}: {e}") from e
    finally:
        conn.close()

def csv_to_dataframe(csv_file: str = str(DEFAULT_CSV_PATH)) -> pd.DataFrame:
    """
    Read a CSV file into a pandas DataFrame.
    Assumes the first row contains headers.
    """
    return pd.read_csv(csv_file, header=0)


def add_tickers_from_csv(
    csv_file: str = str(DEFAULT_CSV_PATH),
    db_path: str= str(DATA_PATH),
) -> int:
    """Add every nonblank ticker in the CSV and return the number processed."""
    tickers = csv_to_dataframe(csv_file)
    if "Ticker" not in tickers.columns:
        raise ValueError(f"{csv_file!r} must contain a 'Ticker' column")

    processed = 0
    for value in tickers["Ticker"].dropna():
        ticker = str(value).strip()
        if ticker:
            add_ticker(ticker, db_path)
            processed += 1
            print(f"Added/updated ticker: {ticker}")

    return processed

#add_tickers_from_csv()
print(query_ticker_info('AAPL'))


