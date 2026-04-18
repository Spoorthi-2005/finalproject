import sqlite3
conn = sqlite3.connect("pqbank.db")
c = conn.cursor()
c.execute("SELECT email, role, status FROM users WHERE role IN ('admin', 'teller', 'manager', 'sender')")
for row in c.fetchall():
    print(f"Role={row[1]} | Status={row[2]} | Email={row[0]}")
conn.close()
