#!/usr/bin/env python3
"""
One‑time migration script to ensure the users table exists and has the new columns.
Run this after pulling code that adds new User fields (age, guardian_email, guardian_phone).
"""
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "app" / "pqbank.db"

def migrate():
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()

    # Ensure users table exists (create if missing)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY,
        email TEXT UNIQUE NOT NULL,
        full_name TEXT NOT NULL,
        role TEXT NOT NULL,
        password_hash TEXT,
        status TEXT NOT NULL DEFAULT 'active',
        public_key TEXT,
        age INTEGER,
        guardian_email TEXT,
        guardian_phone TEXT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # Add missing columns if they don't exist (SQLite-safe approach)
    try:
        cursor.execute("ALTER TABLE users ADD COLUMN age INTEGER;")
    except sqlite3.OperationalError:
        pass  # column already exists

    try:
        cursor.execute("ALTER TABLE users ADD COLUMN guardian_email TEXT;")
    except sqlite3.OperationalError:
        pass

    try:
        cursor.execute("ALTER TABLE users ADD COLUMN guardian_phone TEXT;")
    except sqlite3.OperationalError:
        pass

    conn.commit()
    conn.close()
    print("Migration completed: users table ensured with new columns.")

if __name__ == "__main__":
    migrate()
