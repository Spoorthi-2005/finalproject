from datetime import datetime, timedelta, timezone
import re
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Header
from jose import jwt, JWTError
from passlib.context import CryptContext
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from .. import models, schemas

# Monkeypatch for passlib compatibility with bcrypt 4.0+
import bcrypt
class BcryptAbout:
    __version__ = getattr(bcrypt, "__version__", "4.0.0")
bcrypt.__about__ = BcryptAbout

router = APIRouter(prefix="/auth", tags=["auth"])

pwd_context = CryptContext(schemes=["bcrypt_sha256", "bcrypt"], deprecated="auto")

ROLE_SENDER = "sender"
ADMIN_CREATABLE_ROLES = {"sender", "receiver", "teller", "manager", "auditor", "admin", "regulator"}


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    # Truncate password to 72 bytes for bcrypt compatibility
    if len(password.encode('utf-8')) > 72:
        password = password.encode('utf-8')[:72].decode('utf-8', errors='ignore')
    return pwd_context.verify(password, password_hash)


def strong_password(password: str) -> bool:
    # At least 8 chars, upper, lower, digit, special
    if len(password) < 8:
        return False
    if not re.search(r"[A-Z]", password):
        return False
    if not re.search(r"[a-z]", password):
        return False
    if not re.search(r"\d", password):
        return False
    if not re.search(r"[^A-Za-z0-9]", password):
        return False
    return True


def create_access_token(*, user: models.User) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
    jti = str(uuid.uuid4())
    payload = {
        "sub": str(user.id),
        "role": user.role or "user",
        "name": user.full_name or "User",
        "exp": int(expire.timestamp()),
        "jti": jti,
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


async def get_current_user(
    db: Session = Depends(get_db),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
) -> models.User:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated")
    token = authorization.split(" ", 1)[1]
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.jwt_algorithm])
        user_id = int(payload.get("sub"))
        role = payload.get("role")
        if not user_id or not role:
            raise HTTPException(status_code=401, detail="Invalid token")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user or user.status != "active":
        raise HTTPException(status_code=401, detail="User inactive or not found")
    return user


def require_role(*roles: str):
    def _dep(user: models.User = Depends(get_current_user)) -> models.User:
        if user.role not in roles:
            raise HTTPException(status_code=403, detail="Forbidden")
        return user
    return _dep


@router.post("/register", response_model=schemas.UserOut)
def register_user(data: schemas.UserCreate, db: Session = Depends(get_db)):
    # Regulator-compliant: ONLY 'sender' can self-register
    if data.role != ROLE_SENDER:
        raise HTTPException(status_code=400, detail="Only 'sender' can self-register")
    if not strong_password(data.password):
        raise HTTPException(status_code=400, detail="Weak password: min 8, upper, lower, digit, special required")

    exists = db.query(models.User).filter(models.User.email == data.email).first()
    if exists:
        raise HTTPException(status_code=400, detail="Email already registered")

    # Enforce guardian email for young users (parent protection)
    if data.age is not None and data.age <= 25 and not data.guardian_email:
        raise HTTPException(
            status_code=400,
            detail="Guardian email is required for users aged 25 or below (Parent Protection)"
        )

    user = models.User(
        email=data.email,
        full_name=data.full_name,
        role=data.role,
        password_hash=hash_password(data.password),
        status="active",
        public_key=data.public_key,
        age=data.age,
        guardian_email=data.guardian_email,
        guardian_phone=data.guardian_phone,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=schemas.TokenOut)
def login(data: schemas.LoginRequest, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(func.lower(models.User.email) == func.lower(data.email)).first()
    if not user or not user.password_hash or not verify_password(data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    if user.status != "active":
        raise HTTPException(status_code=403, detail="User disabled")
    token = create_access_token(user=user)
    return schemas.TokenOut(
        access_token=token,
        token_type="bearer",
        role=user.role,
        full_name=user.full_name or "User",
        email=user.email,
        user_id=user.id,
        pq_public_key=getattr(user, 'public_key', None),
    )


@router.post("/logout")
def logout(_: models.User = Depends(get_current_user)):
    # Stateless JWT: implement token revocation if needed using models.Token
    return {"status": "ok"}


@router.post("/admin/create-user", response_model=schemas.UserOut)
def admin_create_user(
    data: schemas.AdminCreateUser,
    db: Session = Depends(get_db),
    _: models.User = Depends(require_role("admin")),
):
    if data.role not in ADMIN_CREATABLE_ROLES:
        raise HTTPException(status_code=400, detail="Invalid role")
    if not strong_password(data.password):
        raise HTTPException(status_code=400, detail="Weak password")
    exists = db.query(models.User).filter(models.User.email == data.email).first()
    if exists:
        raise HTTPException(status_code=400, detail="Email already registered")

    user = models.User(
        email=data.email,
        full_name=data.full_name,
        role=data.role,
        password_hash=hash_password(data.password),
        status=data.status,
        public_key=data.public_key,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user
