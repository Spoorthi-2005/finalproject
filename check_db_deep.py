
import sqlite3
import os

db_path = "c:\\Users\\Spoorthi Garikipati\\Desktop\\finalyear_project\\pqbank\\pqbank.db"
conn = sqlite3.connect(db_path)
cursor = conn.cursor()
cursor.execute("SELECT id, status, risk_level FROM transactions WHERE status IN ('pending', 'parent_approval_pending')")
rows = cursor.fetchall()
print("Pending/Parent transactions found:", len(rows))
for r in rows:
    print(r)

# Check signatures for these
for r in rows:
    txid = r[0]
    cursor.execute("SELECT role FROM signatures WHERE transaction_id=?", (txid,))
    sigs = cursor.fetchall()
    print(f"TX {txid} has sags from: {sigs}")

conn.close()
