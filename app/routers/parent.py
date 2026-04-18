from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from ..database import get_db
from .. import models, schemas
from .auth import get_current_user

router = APIRouter(prefix="/parent", tags=["parent"])

@router.post("/transaction/{tx_id}/approve", dependencies=[Depends(get_current_user)])
def parent_approve_transaction(tx_id: int, approve: bool = Query(..., description="True to approve, false to reject"), db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    db_tx = db.query(models.Transaction).filter(models.Transaction.id == tx_id).first()
    if not db_tx or db_tx.status != "parent_approval_pending":
        raise HTTPException(status_code=400, detail="Invalid transaction or not pending parent approval")
        
    creator = db.query(models.User).filter(models.User.id == db_tx.creator_id).first()
    if current_user.email != creator.guardian_email:
        raise HTTPException(status_code=403, detail="You are not authorized as guardian for this transaction")
        
    if approve:
        db_tx.status = "pending"
        alert = db.query(models.Alert).filter(models.Alert.transaction_id == tx_id).first()
        if alert:
            alert.status = "approved"
    else:
        db_tx.status = "rejected"
        alert = db.query(models.Alert).filter(models.Alert.transaction_id == tx_id).first()
        if alert:
            alert.status = "rejected"
            
    db.commit()
    return {"status": "success", "new_tx_status": db_tx.status}

@router.get("/alerts", dependencies=[Depends(get_current_user)])
def get_parent_alerts(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    children = db.query(models.User).filter(models.User.guardian_email == current_user.email).all()
    child_ids = [c.id for c in children]
    
    if not child_ids:
        return []
    
    alerts = db.query(models.Alert).filter(models.Alert.user_id.in_(child_ids)).order_by(models.Alert.id.desc()).all()
    
    result = []
    for a in alerts:
        tx = db.query(models.Transaction).filter(models.Transaction.id == a.transaction_id).first()
        child_name = next(c.full_name for c in children if c.id == a.user_id)
        result.append({
            "alert_id": a.id,
            "child_name": child_name,
            "transaction_id": a.transaction_id,
            "amount": tx.amount if tx else 0,
            "receiver": tx.to_account if tx else "",
            "risk_level": a.risk_level,
            "message": a.message,
            "status": a.status,
            "created_at": a.created_at.isoformat() if a.created_at else None
        })
    return result

@router.get("/transactions", dependencies=[Depends(get_current_user)])
def get_parent_transactions(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    children = db.query(models.User).filter(models.User.guardian_email == current_user.email).all()
    child_ids = [c.id for c in children]
    
    if not child_ids:
        return []
        
    txs = db.query(models.Transaction).filter(models.Transaction.creator_id.in_(child_ids)).order_by(models.Transaction.id.desc()).all()
    
    result = []
    for tx in txs:
        child_name = next(c.full_name for c in children if c.id == tx.creator_id)
        result.append({
            "id": tx.id,
            "child_name": child_name,
            "amount": float(tx.amount),
            "from_account": tx.from_account,
            "to_account": tx.to_account,
            "status": tx.status,
            "risk_score": tx.risk_score,
            "risk_level": tx.risk_level,
            "created_at": tx.created_at.isoformat() if tx.created_at else None,
        })
    return result
