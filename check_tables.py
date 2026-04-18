import sqlite3
import os

db_paths = [
    "pqbank.db",
    os.path.join("app", "pqbank.db")
]

for p in db_paths:
    if os.path.exists(p):
        conn = sqlite3.connect(p)
        tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()
        print(f"File: {p}")
        print(f"Tables: {[t[0] for t in tables]}")
        conn.close()
    else:
        print(f"File: {p} NOT FOUND")
