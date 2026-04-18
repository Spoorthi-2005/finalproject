import sqlite3
import os
from datetime import datetime

db_path = "pqbank.db"
out_path = "debug_results.txt"
conn = sqlite3.connect(db_path)

with open(out_path, "w") as f:
    f.write(f"Current Server Time: {datetime.now()}\n")

    f.write("\n--- Latest 10 Transactions ---\n")
    rows = conn.execute("SELECT id, status, risk_level, required_signatures, created_at, amount FROM transactions ORDER BY id DESC LIMIT 10").fetchall()
    for r in rows:
        f.write(f"{r}\n")

    f.write("\n--- Signature Counts for these TXs ---\n")
    for r in rows:
        tx_id = r[0]
        sigs = conn.execute("SELECT role FROM signatures WHERE transaction_id=?", (tx_id,)).fetchall()
        f.write(f"TX {tx_id}: { [s[0] for s in sigs] }\n")

    f.write("\n--- Approved counts for today (approx) ---\n")
    today_str = datetime.now().strftime("%Y-%m-%d")
    approved_today = conn.execute("SELECT count(*) FROM transactions WHERE status='approved' AND created_at LIKE ?", (f"{today_str}%",)).fetchone()[0]
    f.write(f"Approved TODAY ({today_str}): {approved_today}\n")

conn.close()
