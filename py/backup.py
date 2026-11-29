import sqlite3
from pathlib import Path
from datetime import datetime

timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
backup_path = f"backups_stock_data_{timestamp}.db"


with sqlite3.connect("stock_data.db") as conn:
    with sqlite3.connect(backup_path) as backup_conn:
        conn.backup(backup_conn)
