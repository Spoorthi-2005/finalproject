from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_
from typing import List, Dict, Any
from ..routers.auth import require_role, get_current_user
from .. import models
from ..database import get_db
from ..services.crypto_service import signature_service
from ..services.ml_risk import risk_scorer

router = APIRouter(prefix="/dashboards", tags=["dashboards"]) 


@router.get("/sender")
async def sender_dashboard(
    db: Session = Depends(get_db), 
    current_user: models.User = Depends(require_role("sender"))
):
    """Sender dashboard - initiate and track transactions"""
    # Get user's transactions
    # Last 10 transactions where user is the sender (by ID or email match)
    transactions = db.query(models.Transaction).filter(
        or_(
            models.Transaction.creator_id == current_user.id,
            models.Transaction.from_account == current_user.email
        )
    ).order_by(models.Transaction.created_at.desc()).limit(10).all()
    
    tx_list = []
    for tx in transactions:
        tx_list.append({
            "id": tx.id,
            "amount": float(tx.amount),
            "from_account": tx.from_account,
            "to_account": tx.to_account,
            "description": tx.description,
            "status": tx.status,
            "risk_level": tx.risk_level,
            "created_at": tx.created_at.isoformat(),
            "sender_ip": tx.sender_ip or "N/A",
        })
    
    return {
        "dashboard": "sender",
        "user": {
            "id": current_user.id,
            "username": current_user.full_name,
        },
        "recent_transactions": tx_list,
        "stats": {
            "total_transactions": len(transactions),
            "pending": len([t for t in transactions if t.status == "pending"]),
            "approved": len([t for t in transactions if t.status == "approved"]),
            "rejected": len([t for t in transactions if t.status == "rejected"]),
        }
    }


@router.get("/teller")
async def teller_dashboard(
    db: Session = Depends(get_db), 
    current_user: models.User = Depends(require_role("teller"))
):
    """Teller dashboard - first-level approval for all transactions"""
    # Get pending transactions requiring teller signature
    pending_tx = db.query(models.Transaction).filter(
        models.Transaction.status == "pending"
    ).order_by(models.Transaction.created_at.asc()).all()
    
    tx_list = []
    for tx in pending_tx:
        # Check if already signed by teller
        signatures = db.query(models.Signature).filter(
            models.Signature.transaction_id == tx.id,
            models.Signature.role == "teller"
        ).first()
        
        tx_list.append({
            "id": tx.id,
            "amount": float(tx.amount),
            "from_account": tx.from_account,
            "to_account": tx.to_account,
            "description": tx.description,
            "risk_level": tx.risk_level,
            "created_at": tx.created_at.isoformat(),
            "sender_ip": tx.sender_ip or "N/A",
            "already_signed": signatures is not None,
        })
    
    return {
        "dashboard": "teller",
        "user": {
            "id": current_user.id,
            "username": current_user.full_name,
        },
        "pending_transactions": tx_list,
        "stats": {
            "pending_count": len(tx_list),
            "awaiting_signature": len([t for t in tx_list if not t["already_signed"]]),
        }
    }


@router.get("/manager")
async def manager_dashboard(
    db: Session = Depends(get_db), 
    current_user: models.User = Depends(require_role("manager"))
):
    """Manager dashboard - approval for medium and high risk transactions"""
    # Get transactions requiring manager signature (at least 2 signatures)
    pending_tx = db.query(models.Transaction).filter(
        models.Transaction.status == "pending",
        models.Transaction.required_signatures >= 2
    ).order_by(models.Transaction.created_at.asc()).all()
    
    tx_list = []
    for tx in pending_tx:
        # Check teller signature
        teller_sig = db.query(models.Signature).filter(
            models.Signature.transaction_id == tx.id,
            models.Signature.role == "teller"
        ).first()
        
        # Check manager signature
        manager_sig = db.query(models.Signature).filter(
            models.Signature.transaction_id == tx.id,
            models.Signature.role == "manager"
        ).first()
        
        tx_list.append({
            "id": tx.id,
            "amount": float(tx.amount),
            "from_account": tx.from_account,
            "to_account": tx.to_account,
            "description": tx.description,
            "risk_level": tx.risk_level,
            "created_at": tx.created_at.isoformat(),
            "sender_ip": tx.sender_ip or "N/A",
            "teller_signed": teller_sig is not None,
            "already_signed": manager_sig is not None,
            "ready_for_manager": teller_sig is not None and manager_sig is None,
        })
    
    return {
        "dashboard": "manager",
        "user": {
            "id": current_user.id,
            "username": current_user.full_name,
        },
        "pending_transactions": tx_list,
        "stats": {
            "pending_count": len(tx_list),
            "ready_for_approval": len([t for t in tx_list if t["ready_for_manager"]]),
        }
    }


@router.get("/admin")
async def admin_dashboard(
    db: Session = Depends(get_db), 
    current_user: models.User = Depends(require_role("admin"))
):
    """Admin dashboard - final approval for high risk transactions"""
    # Get transactions requiring admin signature (at least 3 signatures)
    pending_tx = db.query(models.Transaction).filter(
        models.Transaction.status == "pending",
        models.Transaction.required_signatures >= 3
    ).order_by(models.Transaction.created_at.asc()).all()
    
    tx_list = []
    for tx in pending_tx:
        # Check previous signatures
        teller_sig = db.query(models.Signature).filter(
            models.Signature.transaction_id == tx.id,
            models.Signature.role == "teller"
        ).first()
        
        manager_sig = db.query(models.Signature).filter(
            models.Signature.transaction_id == tx.id,
            models.Signature.role == "manager"
        ).first()
        
        admin_sig = db.query(models.Signature).filter(
            models.Signature.transaction_id == tx.id,
            models.Signature.role == "admin"
        ).first()
        
        tx_list.append({
            "id": tx.id,
            "amount": float(tx.amount),
            "from_account": tx.from_account,
            "to_account": tx.to_account,
            "description": tx.description,
            "risk_level": tx.risk_level,
            "created_at": tx.created_at.isoformat(),
            "sender_ip": tx.sender_ip or "N/A",
            "teller_signed": teller_sig is not None,
            "manager_signed": manager_sig is not None,
            "already_signed": admin_sig is not None,
            "ready_for_admin": teller_sig is not None and manager_sig is not None and admin_sig is None,
        })
    
    return {
        "dashboard": "admin",
        "user": {
            "id": current_user.id,
            "username": current_user.full_name,
        },
        "pending_transactions": tx_list,
        "stats": {
            "pending_count": len(tx_list),
            "ready_for_approval": len([t for t in tx_list if t["ready_for_admin"]]),
        }
    }


@router.get("/auditor")
async def auditor_dashboard(
    db: Session = Depends(get_db), 
    current_user: models.User = Depends(require_role("auditor"))
):
    """Auditor dashboard - read-only access to blockchain ledger"""
    # Get approved transactions for audit
    approved_tx = db.query(models.Transaction).filter(
        models.Transaction.status == "approved"
    ).order_by(models.Transaction.created_at.desc()).limit(50).all()
    
    tx_list = []
    for tx in approved_tx:
        # Get all signatures for this transaction
        signatures = db.query(models.Signature).filter(
            models.Signature.transaction_id == tx.id
        ).all()
        
        sig_list = []
        for sig in signatures:
            sig_list.append({
                "role": sig.role,
                "signature": sig.signature,
                "public_key": sig.public_key,
                "created_at": sig.created_at.isoformat(),
            })
        
        tx_list.append({
            "id": tx.id,
            "amount": float(tx.amount),
            "from_account": tx.from_account,
            "to_account": tx.to_account,
            "description": tx.description,
            "risk_level": tx.risk_level,
            "created_at": tx.created_at.isoformat(),
            "signatures": sig_list,
        })
    
    return {
        "dashboard": "auditor",
        "user": {
            "id": current_user.id,
            "username": current_user.full_name,
        },
        "approved_transactions": tx_list,
        "stats": {
            "total_approved": len(tx_list),
            "risk_distribution": {
                "LOW": len([t for t in tx_list if t["risk_level"] == "LOW"]),
                "MEDIUM": len([t for t in tx_list if t["risk_level"] == "MEDIUM"]),
                "HIGH": len([t for t in tx_list if t["risk_level"] == "HIGH"]),
            }
        }
    }


@router.get("/regulator")
async def regulator_dashboard(
    db: Session = Depends(get_db), 
    current_user: models.User = Depends(require_role("regulator"))
):
    """Regulator dashboard - external oversight with anonymized data"""
    # Get approved transactions with anonymized account numbers
    approved_tx = db.query(models.Transaction).filter(
        models.Transaction.status == "approved"
    ).order_by(models.Transaction.created_at.desc()).limit(100).all()
    
    # Anonymize account numbers (show only last 4 digits)
    tx_list = []
    for tx in approved_tx:
        tx_list.append({
            "id": tx.id,
            "amount": float(tx.amount),
            "from_account": f"****{tx.from_account[-4:]}" if tx.from_account else "****",
            "to_account": f"****{tx.to_account[-4:]}" if tx.to_account else "****",
            "risk_level": tx.risk_level,
            "created_at": tx.created_at.isoformat(),
        })
    
    # Calculate statistics
    total_amount = sum(t["amount"] for t in tx_list)
    risk_counts = {
        "LOW": len([t for t in tx_list if t["risk_level"] == "LOW"]),
        "MEDIUM": len([t for t in tx_list if t["risk_level"] == "MEDIUM"]),
        "HIGH": len([t for t in tx_list if t["risk_level"] == "HIGH"]),
    }
    
    return {
        "dashboard": "regulator",
        "user": {
            "id": current_user.id,
            "username": current_user.full_name,
        },
        "anonymized_transactions": tx_list,
        "statistics": {
            "total_transactions": len(tx_list),
            "total_amount": total_amount,
            "average_amount": total_amount / len(tx_list) if tx_list else 0,
            "risk_distribution": risk_counts,
            "approval_rate": 100.0,  # All shown transactions are approved
        }
    }


@router.get("/system/health")
def system_health(db: Session = Depends(get_db)):
    users = db.query(models.User).count()
    tx_total = db.query(models.Transaction).count()
    tx_pending = db.query(models.Transaction).filter(models.Transaction.status == "pending").count()
    tx_approved = db.query(models.Transaction).filter(models.Transaction.status == "approved").count()
    tx_rejected = db.query(models.Transaction).filter(models.Transaction.status == "rejected").count()
    model_loaded = bool(risk_scorer.model)
    return {
        "users": users,
        "transactions": {
            "total": tx_total,
            "pending": tx_pending,
            "approved": tx_approved,
            "rejected": tx_rejected,
        },
        "crypto_available": True,
        "ml_model_loaded": model_loaded,
    }
