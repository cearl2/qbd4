import sqlite3

with sqlite3.connect("stock_data.db") as conn:
    with sqlite3.connect("backup.db") as backup_conn:
        conn.backup(backup_conn)
