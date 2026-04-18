
import sqlite3
conn = sqlite3.connect('pqbank.db')
cursor = conn.cursor()
cursor.execute("SELECT id, email, role, status FROM users")
rows = cursor.fetchall()
print("-" * 50)
for row in rows:
    print(f"ID: {row[0]} | Email: {row[1]} | Role: {row[2]} | Status: {row[3]}")
print("-" * 50)
conn.close()
