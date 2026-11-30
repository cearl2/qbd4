import sqlite3
from pathlib import Path
from datetime import datetime

timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
source_path = "stock_data.db"
backup_path = Path("./backups") / f"backups_stock_data_{timestamp}.db"
backup_path.parent.mkdir(parents=True, exist_ok=True)


def backup():
    try:
        with sqlite3.connect(source_path) as conn:
            with sqlite3.connect(backup_path) as backup_conn:
                conn.backup(backup_conn)
    except sqlite3.Error as e:
        print(f"Database backup failed: {e}")
    if backup_path.is_file():
        print(timestamp)
        print("fin")
    else:
        print("error")
