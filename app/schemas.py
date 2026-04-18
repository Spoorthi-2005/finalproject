from __future__ import annotations
from pydantic import BaseModel, Field, EmailStr, ConfigDict
from typing import Optional, List, Any
from datetime import datetime


class AdminCreateUser(BaseModel):
    email: EmailStr
    full_name: str
    role: str = Field(pattern=r"^(sender|receiver|teller|manager|auditor|admin|regulator)$")
    password: str
    status: str = Field(pattern=r"^(active|disabled)$", default="active")
    public_key: Optional[str] = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    full_name: Optional[str] = "User"
    email: EmailStr
    user_id: int
    pq_public_key: Optional[str] = None


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str
    role: str = Field(pattern=r"^(sender)$")
    password: str
    public_key: Optional[str] = None
    age: Optional[int] = None
    guardian_email: Optional[EmailStr] = None
    guardian_phone: Optional[str] = None


class UserOut(BaseModel):
    id: int
    email: EmailStr
    full_name: str
    role: str
    created_at: datetime
    age: Optional[int] = None
    guardian_email: Optional[EmailStr] = None
    guardian_phone: Optional[str] = None

    model_config = ConfigDict(from_attributes=True, protected_namespaces=())


class TransactionCreate(BaseModel):
    amount: float
    from_account: str
    to_account: str
    description: str = ""
    timestamp: str  # ISO time from client included in hash


class SignatureOut(BaseModel):
    id: int
    signer_id: int
    timestamp: Optional[str] = ""
    role: Optional[str] = "teller"
    signature: Optional[str] = ""
    public_key: Optional[str] = ""
    transaction_hash: Optional[str] = ""
    nonce: Optional[str] = None
    feature_hash: Optional[str] = None
    prediction_hash: Optional[str] = None
    model_hash: Optional[str] = None
    created_at: Any
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())


class OTPGenerateRequest(BaseModel):
    amount: float
    to_account: str


class OTPVerifyRequest(BaseModel):
    otp: str
    amount: float
    to_account: str


class SignRequest(BaseModel):
    signer_id: int
    signature: str  # hex/base64 of signature bytes over tx_hash|signer_id|timestamp
    timestamp: str  # ISO time bound into signature


class TransactionOut(BaseModel):
    id: Optional[int] = 0
    amount: Optional[float] = 0.0
    from_account: Optional[str] = "Unknown"
    to_account: Optional[str] = "Unknown"
    description: Optional[str] = ""
    status: str
    risk_score: Optional[float] = 0.0
    risk_level: Optional[str] = "LOW"
    required_signatures: int = 1
    otp_verified: Optional[bool] = False
    sender_ip: Optional[str] = None
    signatures: List[SignatureOut] = []
    created_at: Any
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())


class AuditLogOut(BaseModel):
    id: int
    transaction_id: int
    action: str
    actor_id: Optional[int]
    payload_hash: str
    prev_hash: str
    curr_hash: str
    created_at: Any
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())
class NotificationOut(BaseModel):
    id: int
    user_id: int
    message: str
    status: str
    created_at: Any
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())
