import sqlite3
import os

db_path = "pqbank.db"
conn = sqlite3.connect(db_path)
rows = conn.execute("SELECT DISTINCT role FROM users").fetchall()
with open("role_check.txt", "w") as f:
    f.write(str([r[0] for r in rows]))
conn.close()
