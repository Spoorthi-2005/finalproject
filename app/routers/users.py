from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..database import get_db
from .. import models, schemas
from .auth import require_role, strong_password, hash_password, ADMIN_CREATABLE_ROLES

router = APIRouter(prefix="/users", tags=["users"])


@router.post("/", response_model=schemas.UserOut, dependencies=[Depends(require_role("admin"))])
def create_user(user: schemas.AdminCreateUser, db: Session = Depends(get_db)):
    if user.role not in ADMIN_CREATABLE_ROLES:
        raise HTTPException(status_code=400, detail="Invalid role")
    if not strong_password(user.password):
        raise HTTPException(status_code=400, detail="Weak password")
    exists = db.query(models.User).filter(models.User.email == user.email).first()
    if exists:
        raise HTTPException(status_code=400, detail="Email already registered")
    db_user = models.User(
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        password_hash=hash_password(user.password),
        status=user.status,
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user


@router.get("", response_model=list[schemas.UserOut], dependencies=[Depends(require_role("admin", "regulator"))])
def list_users(db: Session = Depends(get_db)):
    return db.query(models.User).all()
