from pydantic_settings import BaseSettings
from pathlib import Path

class Settings(BaseSettings):
    app_name: str = "PQBank Security"
    api_prefix: str = "/api"
    database_url: str = f"sqlite:///{Path(__file__).resolve().parent.parent / 'pqbank.db'}"
    secret_key: str = "CHANGE_ME_IN_PROD"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60  # 1 hour
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000", "*"]

    # Decision engine defaults (configurable)
    risk_to_threshold: dict[str, int] = {
        "LOW": 1,
        "MEDIUM": 2,
        "HIGH": 3,
    }

    # SMTP Settings (Configure with your real Gmail details for it to work)
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str = "spoorthigarikipati5@gmail.com"
    smtp_pass: str = "nfwc asrk jkff xkfg " 
    smtp_from: str = "PQBank <spoorthigarikipati5@gmail.com>"

    # OTP Settings
    otp_expiry_seconds: int = 60
    otp_max_attempts: int = 3

settings = Settings()
