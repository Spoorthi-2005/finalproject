from sqlalchemy import create_engine, text, inspect
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from .config import settings

# Create database engine
engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False} if "sqlite" in settings.database_url else {}
)

# Create session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Create base class for models
Base = declarative_base()

def get_db():
    """Dependency to get database session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def run_light_migrations():
    """Run any necessary database migrations for missing columns."""
    try:
        inspector = inspect(engine)
        
        # Migration map: table -> [(column_name, sql_type, default)]
        migration_map = {
            "users": [
                ("age", "INTEGER", None),
                ("guardian_email", "VARCHAR", None),
                ("guardian_phone", "VARCHAR", None),
            ],
            "transactions": [
                ("sender_ip", "VARCHAR", None),
                ("otp_verified", "INTEGER", "0"),
                ("risk_score", "FLOAT", None),
                ("risk_level", "VARCHAR", None),
                ("required_signatures", "INTEGER", "1"),
                ("creator_id", "INTEGER", None),
            ],
            "signatures": [
                ("nonce", "VARCHAR", None),
                ("feature_hash", "VARCHAR", None),
                ("prediction_hash", "VARCHAR", None),
                ("model_hash", "VARCHAR", None),
                ("signature_payload", "TEXT", None),
                ("signature_data", "TEXT", None),
            ],
            "receivers": [
                ("account_age_days", "INTEGER", "30"),
            ],
        }
        
        with engine.connect() as conn:
            for table_name, columns in migration_map.items():
                if table_name not in inspector.get_table_names():
                    continue
                existing_cols = {c["name"] for c in inspector.get_columns(table_name)}
                for col_name, col_type, default in columns:
                    if col_name not in existing_cols:
                        default_clause = f" DEFAULT {default}" if default else ""
                        stmt = f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_type}{default_clause}"
                        conn.execute(text(stmt))
                        print(f"  Migration: Added column {table_name}.{col_name}")
            conn.commit()
    except Exception as e:
        print(f"  Light migration note: {e}")

