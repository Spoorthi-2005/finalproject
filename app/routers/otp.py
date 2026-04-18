from __future__ import annotations
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import secrets
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..database import get_db
from .. import models, schemas
from ..config import settings
from .auth import get_current_user

router = APIRouter(tags=["otp"])

def send_otp_email(email: str, otp: str):
    # Safety Check: If password is still the placeholder, just log to terminal
    if settings.smtp_pass == "YOUR_16_CHARACTER_APP_PASSWORD":
        print("\n" + "!"*50)
        print(f"📧 SMTP NOT CONFIGURED. OTP for {email}: {otp}")
        print("!"*50 + "\n")
        return True

    try:
        msg = MIMEMultipart()
        msg['From'] = settings.smtp_from
        msg['To'] = email
        msg['Subject'] = "Your PQBank Transaction Verification Code"
        
        body = f"""
        <div style="font-family: Arial, sans-serif; padding: 20px; color: #333; max-width: 500px; margin: auto; border: 1px solid #eee; border-radius: 10px;">
            <h2 style="color: #2563eb; text-align: center;">PQBank Secure OTP</h2>
            <p>You have initiated a new transaction. Please use the following code to authorize it:</p>
            <div style="font-size: 36px; font-weight: bold; background: #f3f4f6; padding: 20px; text-align: center; border-radius: 8px; margin: 20px 0; color: #1e40af; letter-spacing: 10px; border: 1px dashed #2563eb;">
                {otp}
            </div>
            <p style="color: #ef4444; font-size: 14px; text-align: center; font-weight: bold;">⚠️ This code expires in 60 seconds.</p>
            <p style="color: #6b7280; font-size: 14px;">If you did not initiate a transfer of funds from your account, please contact our support immediately.</p>
            <hr style="border: none; border-top: 1px solid #e5e7eb; margin: 20px 0;">
            <p style="font-size: 11px; color: #9ca3af; text-align: center;">🛡️ Powered by PQBank Hybrid Security Engine</p>
        </div>
        """
        msg.attach(MIMEText(body, 'html'))
        
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as server:
            server.starttls()
            server.login(settings.smtp_user, settings.smtp_pass)
            server.send_message(msg)
        return True
    except Exception as e:
        print(f"❌ Failed to send email: {e}")
        # Still log to terminal for developer convenience
        print(f"📧 DEBUG OTP for {email}: {otp}")
        return True # Return true so demo doesn't break, but error is logged

@router.post("/generate")
def generate_otp(req: schemas.OTPGenerateRequest, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    otp_code = "".join([str(secrets.randbelow(10)) for _ in range(6)])
    expiry = datetime.utcnow() + timedelta(seconds=settings.otp_expiry_seconds)
    
    # Revoke old OTPs for this user
    db.query(models.OTP).filter(models.OTP.user_id == current_user.id).update({"revoked": "true"})
    
    db_otp = models.OTP(
        user_id=current_user.id,
        otp_code=otp_code,
        amount=req.amount,
        to_account=req.to_account,
        expires_at=expiry
    )
    db.add(db_otp)
    db.commit()
    
    send_otp_email(current_user.email, otp_code)
    return {"message": "OTP sent to your registered email"}

@router.post("/verify")
def verify_otp(req: schemas.OTPVerifyRequest, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    db_otp = (
        db.query(models.OTP)
        .filter(models.OTP.user_id == current_user.id)
        .filter(models.OTP.revoked == "false")
        .order_by(models.OTP.id.desc())
        .first()
    )
    
    if not db_otp:
        raise HTTPException(status_code=400, detail="No active OTP session found.")
    
    # Check if amount and receiver match to prevent session spoofing
    if abs(db_otp.amount - req.amount) > 0.01 or db_otp.to_account != req.to_account:
        raise HTTPException(status_code=400, detail="Transaction details do not match OTP session.")

    if db_otp.attempts >= settings.otp_max_attempts:
        db_otp.revoked = "true"
        db.commit()
        raise HTTPException(status_code=400, detail="Maximum attempts exceeded. Please request a new OTP.")
    
    if datetime.utcnow() > db_otp.expires_at:
        db_otp.revoked = "true"
        db.commit()
        raise HTTPException(status_code=400, detail="OTP has expired (60s limit).")
    
    if db_otp.otp_code != req.otp:
        db_otp.attempts += 1
        db.commit()
        attempts_left = settings.otp_max_attempts - db_otp.attempts
        raise HTTPException(status_code=400, detail=f"Invalid OTP code. {attempts_left} attempts remaining.")
        
    # Success
    db_otp.revoked = "true"
    db.commit()
    
    # Optional: Log the success
    print(f"✅ OTP Verified for user {current_user.email}")
    
    return {"message": "Verification Successful", "verified": True}
