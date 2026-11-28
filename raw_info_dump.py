"""
Uses yfinance to request ticker information and store it in a SQLite database.
accepts a .csv of ticker symbols and stores the raw info.
"""
import sqlite3 
import json
import yfinance as yf
from yfinance.exceptions import YFRateLimitError
import pandas as pd
from datetime import datetime, timezone

conn = sqlite3.connect("stock_data.db")
conn.execute("""
CREATE TABLE IF NOT EXISTS ticker_info_raw (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    ticker TEXT NOT NULL,
    raw_data TEXT NOT NULL
)
""")
conn.commit()


def yf_info(ticker: str, request_type: str = "info"):
    """
    Make a yfinance request.
    Stop execution if Yahoo Finance rate-limits the request.
    """

    try:
        stock = yf.Ticker(ticker)

        if request_type == "info":
            return stock.info

        else:
            raise ValueError(f"Unknown request type: {request_type}")

    except YFRateLimitError as error:
        raise RuntimeError(
            f"Yahoo Finance rate limit reached while requesting {ticker}. "
            "Stopping execution."
        ) from error

def save_ticker_info(ticker_symbol):

    # Request ticker information
    ticker_info = yf_info(ticker_symbol, request_type="info")

    # Convert dictionary to JSON string
    raw_data = json.dumps(ticker_info, default=str)

    # Record request timestamp
    timestamp = datetime.now(timezone.utc).isoformat()

    # Insert into SQLite
    conn.execute("""
        INSERT INTO ticker_info_raw (
            timestamp,
            ticker,
            raw_data
        )
        VALUES (?, ?, ?)
    """, (timestamp, ticker_symbol, raw_data))

    conn.commit()

    df = pd.read_sql_query("""
    SELECT *
    FROM ticker_info_raw
    ORDER BY timestamp DESC
""", conn)

    return None

def get_ticker_info(ticker: str) -> pd.DataFrame:

    query = """
        SELECT *
        FROM ticker_info_raw
        WHERE ticker = ?
        ORDER BY timestamp DESC
        LIMIT 1
    """

    return pd.read_sql_query(query, conn, params=(ticker,))

def csv_to_dataframe(csv_file: str) -> pd.DataFrame:
    """
    Read a CSV file into a pandas DataFrame.
    Assumes the first row contains headers.
    """
    return pd.read_csv(csv_file, header=0)

def dump_csv(csv_file):
    #accepts a .csv of ticker symbols and stores the raw info.
    data = csv_to_dataframe(csv_file)
    for ticker in data['Ticker']:
        save_ticker_info(ticker)
        print(f"Saved info for ticker: {ticker}")

def batch_dump(csv_file, range_start, range_end):
    #accepts a .csv of ticker symbols and stores the raw info.
    data = csv_to_dataframe(csv_file)
    for ticker in data['Ticker'][range_start:range_end]:
        save_ticker_info(ticker)
        print(f"Saved info for ticker: {ticker}")

def read_dump(csv_file):
    #accepts a .csv of ticker symbols and stores the raw info.
    data = csv_to_dataframe(csv_file)
    df = pd.DataFrame()
    for ticker in data['Ticker']:
        df = pd.concat([df, get_ticker_info(ticker)])
    return df

def next(csv_file):
    increment = 1000
    counter =  0
    user = "y"
    while user == "y":
        user = input("y to continue or n to stop: ")
        if user == "y":
            batch_dump(csv_file, counter, counter + increment)
            counter += increment
        else:
            print("Stopping execution.")
            break


next("nasdaq-listed-symbols.csv")
#batch_dump("nyse-listed.csv", 0, 10)
#a = read_dump("nyse-listed.csv")

#data = csv_to_dataframe("nasdaq-listed-symbols.csv")
#print(data['Ticker'])
#save_ticker_info("NAAS")


