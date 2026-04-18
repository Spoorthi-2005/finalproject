import sqlite3
import os

db_path = "pqbank.db"
conn = sqlite3.connect(db_path)

print("\n--- Latest 10 Transactions and their creators ---")
rows = conn.execute("SELECT id, creator_id, amount FROM transactions ORDER BY id DESC LIMIT 10").fetchall()
for r in rows:
    print(r)

conn.close()
