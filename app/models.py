from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from .database import Base


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    full_name = Column(String, nullable=False)
    role = Column(String, nullable=False)  # sender, receiver, teller, manager, auditor, admin, regulator
    password_hash = Column(String, nullable=True)
    status = Column(String, nullable=False, default="active")
    public_key = Column(Text, nullable=True)  # optional for later PQC features
    age = Column(Integer, nullable=True)
    guardian_email = Column(String, nullable=True)
    guardian_phone = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class Transaction(Base):
    __tablename__ = "transactions"
    id = Column(Integer, primary_key=True, index=True)
    amount = Column(Float, nullable=False)
    from_account = Column(String, index=True, nullable=False)
    to_account = Column(String, index=True, nullable=False)
    description = Column(String, default="")
    status = Column(String, default="pending")  # pending, approved, rejected
    risk_score = Column(Float)
    risk_level = Column(String)
    required_signatures = Column(Integer, default=1)
    creator_id = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    otp_verified = Column(Integer, default=0)  # 0 or 1 for SQLite compatibility
    sender_ip = Column(String, nullable=True)

    signatures = relationship("Signature", back_populates="transaction", cascade="all, delete-orphan")


class Signature(Base):
    __tablename__ = "signatures"
    id = Column(Integer, primary_key=True, index=True)
    transaction_id = Column(Integer, ForeignKey("transactions.id"), nullable=False)
    signer_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    timestamp = Column(String, nullable=False)
    role = Column(String, nullable=False)
    signature = Column(Text, nullable=False)
    public_key = Column(Text, nullable=False)
    transaction_hash = Column(String, nullable=False)
    
    # New Part 3 security fields
    nonce = Column(String, nullable=True)
    feature_hash = Column(String, nullable=True)
    prediction_hash = Column(String, nullable=True)
    model_hash = Column(String, nullable=True)
    signature_payload = Column(Text, nullable=True)  # JSON-encoded full signed message
    signature_data = Column(Text, nullable=True)     # Legacy support
    
    created_at = Column(DateTime, default=datetime.utcnow)
    transaction = relationship("Transaction", back_populates="signatures")


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id = Column(Integer, primary_key=True, index=True)
    transaction_id = Column(Integer, index=True, nullable=False)
    action = Column(String, nullable=False)  # created, signed, approved
    actor_id = Column(Integer, nullable=True)
    payload_hash = Column(String, nullable=False)
    prev_hash = Column(String, nullable=False)
    curr_hash = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class Token(Base):
    __tablename__ = "tokens"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, index=True, nullable=False)
    jti = Column(String, unique=True, index=True, nullable=False)
    expires_at = Column(DateTime, nullable=False)
    revoked = Column(String, nullable=False, default="false")  # 'true'/'false' for simplicity
    created_at = Column(DateTime, default=datetime.utcnow)


class OTP(Base):
    __tablename__ = "otps"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    otp_code = Column(String, nullable=False)
    amount = Column(Float, nullable=False)
    to_account = Column(String, nullable=False)
    attempts = Column(Integer, default=0)
    revoked = Column(String, default="false")  # 'true'/'false'
    expires_at = Column(DateTime, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class Notification(Base):
    __tablename__ = "notifications"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    message = Column(Text, nullable=False)
    status = Column(String, default="unread")  # read, unread
    created_at = Column(DateTime, default=datetime.utcnow)


class Receiver(Base):
    __tablename__ = "receivers"
    id = Column(Integer, primary_key=True, index=True)
    receiver_id = Column(String, unique=True, index=True, nullable=False)
    total_transactions = Column(Integer, default=0)
    fraud_reports = Column(Integer, default=0)
    reputation_score = Column(Float, default=10.0)
    account_age_days = Column(Integer, default=30)


class Alert(Base):
    __tablename__ = "alerts"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    transaction_id = Column(Integer, ForeignKey("transactions.id"), nullable=True)
    risk_level = Column(String, nullable=False)
    message = Column(Text, nullable=False)
    status = Column(String, default="pending")  # pending, resolved
    created_at = Column(DateTime, default=datetime.utcnow)
