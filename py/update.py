# runs automagically from chron schedule
#does a databse backup
#updates db using yfinance - 2 days of raw ohclv data
#when completed backs up db again

import sqlite3
from contextlib import closing
from backup import backup
from stock_history import update_stock_data
DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "test.db"

backup()
with closing(sqlite3.connect(DEFAULT_DB_PATH)) as connection:
    update_stock_data(
        connection=connection,
        stock_start_id=0,
        stock_end_id=9102,
        period="3d",
    )

