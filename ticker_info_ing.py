"""
Ingest raw ticker information from ticker_info_raw into the tickers table.
"""

import json
import sqlite3
from typing import Any


TickerValues = tuple[str, str | None, str | None, str | None, str | None, str | None]


def connect_database(db_path: str = "stock_data.db") -> sqlite3.Connection:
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


def get_raw_ticker_rows(conn: sqlite3.Connection) -> list[tuple[str, str]]:
    """Read raw ticker records in chronological order."""
    return conn.execute(
        """
        SELECT ticker, raw_data
        FROM ticker_info_raw
        ORDER BY timestamp ASC, id ASC
        """
    ).fetchall()


def parse_ticker_info(ticker: str, raw_data: str) -> TickerValues | None:
    """Parse raw JSON and extract fields for one ticker."""
    try:
        info: Any = json.loads(raw_data)
    except (json.JSONDecodeError, TypeError) as error:
        print(f"Skipping {ticker}: invalid JSON ({error})")
        return None

    if not isinstance(info, dict):
        print(f"Skipping {ticker}: JSON data is not an object")
        return None

    return (
        info.get("symbol") or ticker,
        info.get("longName"),
        info.get("fullExchangeName"),
        info.get("currency"),
        info.get("sector"),
        info.get("industry"),
    )


def upsert_ticker(conn: sqlite3.Connection, values: TickerValues) -> None:
    """Insert or update one ticker record."""
    conn.execute(
        """
        INSERT INTO tickers (
            symbol,
            company_name,
            exchange,
            currency,
            sector,
            industry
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


def ingest_ticker_info(db_path: str = "stock_data.db") -> int:
    """Process raw ticker records and return the number of valid records."""
    conn = connect_database(db_path)
    ingested = 0

    try:
        create_tickers_table(conn)
        rows = get_raw_ticker_rows(conn)

        for ticker, raw_data in rows:
            values = parse_ticker_info(ticker, raw_data)
            if values is not None:
                upsert_ticker(conn, values)
                ingested += 1

        conn.commit()
    finally:
        conn.close()

    return ingested



