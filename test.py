import sqlite3
import numpy as np
import pandas as pd
import yfinance as yf


def csv_to_dataframe(csv_file: str) -> pd.DataFrame:
    return pd.read_csv(csv_file, header=0)


#sqlite3 setup
conn = sqlite3.connect("stock_data.db")
conn.execute("PRAGMA foreign_keys = ON")




# Ticker master table
conn.execute("""
CREATE TABLE IF NOT EXISTS tickers (
    ticker_id INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol TEXT NOT NULL UNIQUE,
    company_name TEXT,
    exchange TEXT DEFAULT 'NYSE',
    currency TEXT DEFAULT 'USD',
    sector TEXT,
    industry TEXT
)
""")

# Daily OHLCV table
conn.execute("""
CREATE TABLE IF NOT EXISTS daily_prices (
    ticker_id INTEGER NOT NULL,
    date TEXT NOT NULL,

    open REAL,
    high REAL,
    low REAL,
    close REAL,
    adj_close REAL,
    volume INTEGER,

    PRIMARY KEY (ticker_id, date),

    FOREIGN KEY (ticker_id)
        REFERENCES tickers(ticker_id)
)
""")


# Useful indexes for time-series queries
conn.execute("""
CREATE INDEX IF NOT EXISTS idx_daily_prices_date
ON daily_prices(date)
""")

conn.execute("""
CREATE INDEX IF NOT EXISTS idx_daily_prices_ticker_date
ON daily_prices(ticker_id, date)
""")
