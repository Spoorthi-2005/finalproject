import sqlite3
import os

db_path = 'pqbank.db'

def migrate():
    if not os.path.exists(db_path):
        print(f"Database {db_path} not found.")
        return

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    try:
        print("Checking for 'otp_verified' column in 'transactions' table...")
        cursor.execute("PRAGMA table_info(transactions)")
        columns = [column[1] for column in cursor.fetchall()]
        
        if 'otp_verified' not in columns:
            print("Adding 'otp_verified' column to 'transactions' table...")
            cursor.execute("ALTER TABLE transactions ADD COLUMN otp_verified INTEGER DEFAULT 0")
            conn.commit()
            print("Column added successfully.")
        else:
            print("Column 'otp_verified' already exists.")
            
    except Exception as e:
        print(f"Error during migration: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    migrate()
