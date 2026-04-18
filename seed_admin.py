from passlib.context import CryptContext
from app.database import SessionLocal
from app import models

pwd = CryptContext(schemes=["bcrypt_sha256"], deprecated="auto")
email = "admin@example.com"
full_name = "Admin"
password = "Str0ng!Pass"

db = SessionLocal()
try:
    u = db.query(models.User).filter(models.User.email == email).first()
    if not u:
        u = models.User(
            email=email,
            full_name=full_name,
            role="admin",
            password_hash=pwd.hash(password),
            status="active",
        )
        db.add(u)
        db.commit()
        print("Admin created:", email)
    else:
        print("Admin already exists:", email)
finally:
    db.close()