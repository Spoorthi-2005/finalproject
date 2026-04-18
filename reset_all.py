import sys
import sqlite3
from pathlib import Path

# Add project root to sys.path so we can import from app
project_root = Path(__file__).resolve().parent
sys.path.append(str(project_root))

from app.routers.auth import hash_password

conn = sqlite3.connect("pqbank.db")
c = conn.cursor()
hp = hash_password("123")

emails = ["spoorthigarikipati5@gmail.com", "admin@example.com", "mahesh@gmail.com"]

for email in emails:
    c.execute("UPDATE users SET password_hash=?, status='active' WHERE email=?", (hp, email))
    if c.rowcount > 0:
        print(f"RESET SUCCESS: {email} set to 123")
    else:
        print(f"SKIPPED (Not in DB): {email}")

conn.commit()
conn.close()
