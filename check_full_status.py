import sqlite3
import os

db_path = "pqbank.db"
if not os.path.exists(db_path):
    print("DB not found")
    exit(1)

conn = sqlite3.connect(db_path)
print("--- Transactions (Latest 5) ---")
rows = conn.execute("SELECT id, amount, status, risk_level, required_signatures, created_at FROM transactions ORDER BY id DESC LIMIT 5").fetchall()
for r in rows:
    print(r)

print("\n--- Approved counts per date ---")
counts = conn.execute("SELECT date(created_at), status, count(*) FROM transactions GROUP BY date(created_at), status").fetchall()
for c in counts:
    print(c)

print("\n--- Signatures counts per transaction ---")
sigs = conn.execute("SELECT transaction_id, role, count(*) FROM signatures GROUP BY transaction_id, role").fetchall()
for s in sigs:
    print(s)

conn.close()
