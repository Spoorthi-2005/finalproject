
import sqlite3
import os

db_path = "c:\\Users\\Spoorthi Garikipati\\Desktop\\finalyear_project\\pqbank\\pqbank.db"
if not os.path.exists(db_path):
    print("DB not found at", db_path)
else:
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT id, amount, status, risk_level, required_signatures FROM transactions ORDER BY id DESC LIMIT 10")
    rows = cursor.fetchall()
    print("Last 10 transactions:")
    for r in rows:
        print(r)
    
    cursor.execute("SELECT count(*) FROM signatures")
    sigs = cursor.fetchone()[0]
    print(f"Total signatures: {sigs}")
    conn.close()
