from __future__ import annotations
from datetime import datetime, timedelta
from typing import Dict, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import and_, or_, func
from sqlalchemy.orm import Session

from ..database import get_db
from .. import models, schemas
from ..config import settings
from ..services.crypto_service import signature_service
from ..services.blockchain import BlockchainValidator
from ..services.ml_risk import risk_scorer
from ..services.audit import append_log
from .auth import require_role, get_current_user
from ..services.notification import create_notification, send_transaction_receipt, send_parent_alert
import hashlib

router = APIRouter(prefix="/transactions", tags=["transactions"])


def canonical_tx_payload(data: Dict) -> bytes:
    # bind client timestamp into hash to defend replay; server also stores tx created_at
    ordered = (
        f"amount={data['amount']}|from={data['from_account']}|to={data['to_account']}|"
        f"desc={data.get('description','')}|client_ts={data['timestamp']}"
    ).encode("utf-8")
    return ordered


@router.post("/", response_model=schemas.TransactionOut, dependencies=[Depends(require_role("sender"))])
def create_transaction(
    tx: schemas.TransactionCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    client_ip = request.client.host if request.client else "unknown"
    # Calculate risk using ML (or heuristic fallback)
    # Derive simple behavior features to avoid constant LOW scores
    now = datetime.utcnow()
    last_10_min = now - timedelta(minutes=10)
    last_24_h = now - timedelta(hours=24)
    # Count recent transactions by this sender to estimate velocity/frequency
    recent_10 = (
        db.query(models.Transaction)
        .filter(models.Transaction.creator_id == current_user.id)
        .filter(models.Transaction.created_at >= last_10_min)
        .count()
    )
    recent_24 = (
        db.query(models.Transaction)
        .filter(models.Transaction.creator_id == current_user.id)
        .filter(models.Transaction.created_at >= last_24_h)
        .count()
    )
    # velocity: tx per minute over last 10 minutes
    velocity = recent_10 / 10.0
    frequency_24h = float(recent_24)

    from ..services.scam import (
        calculate_graph_fraud_score,
        calculate_receiver_reputation,
        detect_scam,
        upsert_receiver_on_fraud_report,
    )
    
    graph_score = calculate_graph_fraud_score(db, tx.to_account)
    receiver_info = calculate_receiver_reputation(db, tx.to_account)
    rep_risk = receiver_info["risk"]
    scam_prob = detect_scam(tx.description)

    # Hard block for scam-like payment requests (Telegram job scams / phishing payment requests)
    if scam_prob > 0.7:
        # Instead of 'rejected', make it 'pending' with HIGH risk and alert.
        db_tx = models.Transaction(
            amount=tx.amount,
            from_account=tx.from_account,
            to_account=tx.to_account,
            description=tx.description,
            status="pending", 
            risk_score=scam_prob,
            risk_level="HIGH",
            required_signatures=3,
            creator_id=current_user.id,
            sender_ip=client_ip,
        )
        db.add(db_tx)
        db.commit()
        db.refresh(db_tx)

        # Alerts and logging stay the same...
        alert = models.Alert(
            user_id=current_user.id,
            transaction_id=db_tx.id,
            risk_level="HIGH",
            message=f"Scam-like risk flagged (prob: {scam_prob:.2f}). Requires admin review.",
            status="flagged",
        )
        db.add(alert)
        db.commit()

        append_log(db, transaction_id=db_tx.id, action="flagged_as_scam", actor_id=current_user.id, payload={"prob": scam_prob})
        return db_tx

    features = {
        "amount": tx.amount,
        "from_account": tx.from_account,
        "to_account": tx.to_account,
        "velocity": velocity,
        "frequency_24h": frequency_24h,
        "graph_fraud_score": graph_score,
        "receiver_reputation_risk": rep_risk,
        "scam_message_probability": scam_prob,
        "user_age": current_user.age if current_user.age is not None else 0,
    }
    score, level = risk_scorer.score(features)

    # Decide required signatures from the policy map (STRICT 1/2/3 POLICY)
    if level == "HIGH":
        required = 3
    elif level == "MEDIUM":
        required = 2
    else:
        required = 1

    tx_status = "pending"
    if level == "HIGH" and current_user.age is not None and current_user.age <= 25:
        if current_user.guardian_email:
            tx_status = "parent_approval_pending"

    db_tx = models.Transaction(
        amount=tx.amount,
        from_account=tx.from_account,
        to_account=tx.to_account,
        description=tx.description,
        status=tx_status,
        risk_score=score,
        risk_level=level,
        required_signatures=required,
        creator_id=current_user.id,
        sender_ip=client_ip,
    )
    db.add(db_tx)
    db.commit()
    db.refresh(db_tx)
    
    if tx_status == "parent_approval_pending":
        alert = models.Alert(
            user_id=current_user.id,
            transaction_id=db_tx.id,
            risk_level=level,
            message=f"Suspicious HIGH RISK transaction detected\nAmount: ₹{tx.amount}\nReceiver: {tx.to_account}\nRequires Guardian Approval before bank processing.",
            status="pending"
        )
        db.add(alert)
        db.commit()

    # --- TERMINAL OUTPUT FOR USER (Real-time Diagnostic) ---
    print("\n" + "="*50)
    print("🚀 NEW TRANSACTION LOGGED")
    print(f"💰 Amount: ${tx.amount:,.2f}")
    print(f"📊 Risk Score: {score:.4f}")
    print(f"⚠️  Risk Level: {level}")
    print(f"✍️  Required Signatures: {required}")
    print(f"🔍 Reason: {level} risk detected by Hybrid Random Forest Engine")
    print("="*50 + "\n")

    # Append audit genesis for this tx
    transaction_data = {
        "id": db_tx.id,
        "amount": float(db_tx.amount),
        "from_account": db_tx.from_account,
        "to_account": db_tx.to_account,
        "description": db_tx.description,
        "risk_level": db_tx.risk_level,
    }
    payload_hash = signature_service.hash_transaction(transaction_data)
    append_log(
        db,
        transaction_id=db_tx.id,
        action="initiated",
        actor_id=current_user.id,
        payload={
            "tx_hash": payload_hash,
            "risk_score": score,
            "risk_level": level,
            "required_signatures": required,
            "sender": current_user.email,
        },
    )

    return db_tx


@router.post("/{tx_id}/sign", dependencies=[Depends(require_role("teller", "manager", "admin", "auditor"))])
def sign_transaction(
    tx_id: int,
    req: schemas.SignRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    db_tx = db.query(models.Transaction).filter(models.Transaction.id == tx_id).first()
    if not db_tx:
        raise HTTPException(status_code=404, detail="Transaction not found")
    if db_tx.status != "pending":
        # Return a helpful message rather than an error — transaction may already be approved
        from fastapi.responses import JSONResponse
        return JSONResponse(status_code=200, content={
            "signature_id": None,
            "transaction_id": tx_id,
            "transaction_status": db_tx.status,
            "message": f"Transaction is already {db_tx.status.upper()}. No further signatures needed.",
            "blockchain_validated": True,
            "block_created": db_tx.status == "approved",
            "signatures_collected": db_tx.required_signatures,
            "signatures_required": db_tx.required_signatures,
            "blockchain_payload": None,
            "role": current_user.role,
        })

    # Enforce signer is the authenticated user and role is authorized
    if current_user.id != req.signer_id:
        raise HTTPException(status_code=403, detail="Signer must be the authenticated user")
    signer = current_user
    if not signer:
        raise HTTPException(status_code=404, detail="Signer not found")

    # Build transaction data for signing
    transaction_data = {
        "id": db_tx.id,
        "amount": float(db_tx.amount),
        "from_account": db_tx.from_account,
        "to_account": db_tx.to_account,
        "description": db_tx.description,
        "risk_level": db_tx.risk_level,
    }
    
    # Check if user role is authorized for this risk level
    required_roles = signature_service.get_required_signatures(db_tx.risk_level)
    if current_user.role not in required_roles:
        raise HTTPException(
            status_code=403, 
            detail=f"Role '{current_user.role}' not authorized for {db_tx.risk_level} risk transactions"
        )

    # Check signature order requirements
    if current_user.role == "admin" and db_tx.risk_level == "HIGH":
        # Admin can only sign after teller and manager
        teller_sig = db.query(models.Signature).filter(
            models.Signature.transaction_id == tx_id,
            models.Signature.role == "teller"
        ).first()
        manager_sig = db.query(models.Signature).filter(
            models.Signature.transaction_id == tx_id,
            models.Signature.role == "manager"
        ).first()
        if not teller_sig or not manager_sig:
            raise HTTPException(status_code=400, detail="Admin signature requires prior Teller and Manager signatures")
    
    elif current_user.role == "manager" and db_tx.risk_level in ["MEDIUM", "HIGH"]:
        # Manager can only sign after teller
        teller_sig = db.query(models.Signature).filter(
            models.Signature.transaction_id == tx_id,
            models.Signature.role == "teller"
        ).first()
        if not teller_sig:
            raise HTTPException(status_code=400, detail="Manager signature requires prior Teller signature")

    # Create upgraded ECDSA signature
    import json
    from pathlib import Path
    model_hash = ""
    try:
        ver_path = Path("models/model_version.json")
        if ver_path.exists():
            with open(ver_path, "r") as f:
                model_hash = json.load(f).get("model_hash", "")
    except: pass

    # Prediction hash could be hash of the risk score
    prediction_hash = hashlib.sha256(str(db_tx.risk_score).encode()).hexdigest()

    try:
        signature_data = signature_service.sign_transaction(
            current_user.role, 
            transaction_data,
            prediction_hash=prediction_hash,
            model_hash=model_hash
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Signature creation failed: {str(e)}")
    
    # Verify the signature (marks nonce as used)
    if not signature_service.verify_signature(signature_data):
        raise HTTPException(status_code=500, detail="Signature verification failed")

    # Replay defense: prevent duplicate signer
    existing = (
        db.query(models.Signature)
        .filter(models.Signature.transaction_id == tx_id, models.Signature.signer_id == req.signer_id)
        .first()
    )
    if existing:
        raise HTTPException(status_code=409, detail="Signer already signed this transaction")

    payload = signature_data["signature_payload"]
    sig = models.Signature(
        transaction_id=tx_id,
        signer_id=req.signer_id,
        timestamp=req.timestamp,
        role=current_user.role,
        signature=signature_data["signature"],
        public_key=signature_data["public_key"],
        transaction_hash=payload["feature_hash"],
        nonce=payload["nonce"],
        feature_hash=payload["feature_hash"],
        prediction_hash=payload["prediction_hash"],
        model_hash=payload["model_hash"],
        signature_payload=json.dumps(payload),
        signature_data=signature_data["signature"] # Populate legacy field to avoid NOT NULL error
    )
    db.add(sig)
    db.commit()
    db.refresh(sig)

    # Append audit log with role-specific action
    role_action = f"signed_by_{current_user.role}"
    append_log(
        db,
        transaction_id=tx_id,
        action=role_action,
        actor_id=req.signer_id,
        payload={
            "tx_hash": payload["feature_hash"], 
            "signer": req.signer_id, 
            "role": current_user.role,
            "nonce": payload["nonce"]
        },
    )

    # --- TERMINAL OUTPUT FOR SIGNING ---
    print("\n" + "-"*30)
    print(f"✍️  SIGNATURE ADDED")
    print(f"👤 Actor: {current_user.full_name} ({current_user.role})")
    print(f"🔗 TX ID: {tx_id}")
    print(f"🔐 Nonce: {payload['nonce']}")
    
    # Check collection
    current_signatures = db.query(models.Signature).filter(models.Signature.transaction_id == tx_id).all()
    remaining = len(required_roles) - len(current_signatures)
    if remaining > 0:
        print(f"⌛ Progress: {len(current_signatures)}/{len(required_roles)} signatures collected. Need {remaining} more.")
    else:
        print(f"✅ Quorum met! {len(current_signatures)}/{len(required_roles)} signatures collected.")
    print("-"*30 + "\n")

    signature_list = []
    for s in current_signatures:
        signature_list.append({
            "role": s.role,
            "signature": s.signature,
            "public_key": s.public_key,
            "signature_payload": json.loads(s.signature_payload) if s.signature_payload else {}
        })
    
    from ..services.scam import upsert_receiver_on_success, upsert_receiver_on_fraud_report

    # Validate transaction with blockchain layer
    validator = BlockchainValidator()
    validation_result = {"valid": False}
    block_result = {}
    try:
        validation_result = validator.validate_transaction(transaction_data, signature_list)
        
        block_result = {}
        if validation_result["valid"]:
            if len(current_signatures) >= len(required_roles):
                # All validations passed - create block and approve transaction
                db_tx.status = "approved"
                block_result = validator.create_block(validation_result)
                db.commit()

                # Add the missing audit log for the receipt endpoint
                append_log(
                    db,
                    transaction_id=tx_id,
                    action="approved",
                    actor_id=req.signer_id,
                    payload={
                        "block_hash": block_result.get("blockchain_tx_hash", "0x000000000000000000"),
                        "block_index": block_result.get("block", {}).get("block_index", "1"),
                        "approval_chain": block_result.get("block", {}).get("approval_chain", []),
                        "message": "Blockchain anchor confirmed"
                    },
                )
                
                # --- TERMINAL OUTPUT FOR APPROVAL ---
                print("\n" + "="*50)
                print(f"🎉 TRANSACTION APPROVED")
                print(f"🔗 TX ID: {tx_id}")
                print(f"👤 Final Signer: {current_user.full_name} ({current_user.role})")
                print(f"📊 Risk Level: {transaction_data.get('risk_level', 'LOW')}")
                print(f"🔏 Total Signatures: {len(current_signatures)}")
                print(f"⛓️  Block Hash: {block_result.get('block', {}).get('current_block_hash', 'N/A')[:20]}...") # Simplified
                print(f"📡 Blockchain TX: {block_result.get('blockchain_tx_hash', 'N/A')}")
                print("="*50 + "\n")

            # Update receiver reputation on successful approval
            try:
                upsert_receiver_on_success(db, db_tx.to_account)
                db.commit()
            except Exception:
                db.rollback()

            # Trigger Email Receipt immediately
            try:
                creator_user = db.query(models.User).filter(models.User.id == db_tx.creator_id).first()
                if creator_user and creator_user.email:
                    tx_details = {
                        "id": db_tx.id,
                        "amount": float(db_tx.amount),
                        "from_account": db_tx.from_account,
                        "to_account": db_tx.to_account,
                        "timestamp": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
                        "status": "COMPLETED",
                        "blockchain_hash": block_result.get("block", {}).get("current_block_hash", "N/A"),
                    }
                    send_transaction_receipt(creator_user.email, tx_details)
                    
                    # Parent Alert for HIGH RISK transactions by users <= 25
                    if db_tx.risk_level == "HIGH" and creator_user.age is not None and creator_user.age <= 25:
                        if creator_user.guardian_email:
                            send_parent_alert(creator_user.guardian_email, creator_user.full_name, tx_details)
                            # Create DB alert so it appears in Guardian Dashboard
                            alert = models.Alert(
                                user_id=creator_user.id,
                                transaction_id=db_tx.id,
                                risk_level="HIGH",
                                message=(
                                    f"High-Risk Transaction approved by bank\n"
                                    f"Amount: ₹{db_tx.amount}\n"
                                    f"Receiver: {db_tx.to_account}"
                                ),
                                status="approved"
                            )
                            db.add(alert)
                            db.commit()
                            
            except Exception as e:
                print(f"⚠️ Receipt or Alert trigger failed: {e}")
        else:
            # Validation failed - reject transaction
            db_tx.status = "rejected"
            db.commit()

            # Update receiver reputation on fraud-like rejection
            try:
                upsert_receiver_on_fraud_report(db, db_tx.to_account)
                db.commit()
            except Exception:
                db.rollback()
            
            append_log(
                db,
                transaction_id=tx_id,
                action="rejected",
                actor_id=None,
                payload={
                    "reason": validation_result.get("reason", "Unknown validation error"),
                    "signatures": len(current_signatures),
                },
            )
    except Exception as e:
        print(f"❌ Transaction Processing Error: {str(e)}")
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Transaction processing failed: {str(e)}")

    # Return enhanced response with status information
    # Determine user-friendly message
    msg = f"Signature submitted successfully. Transaction {db_tx.status.upper()}."
    blockchain_payload = None
    if db_tx.status == "approved":
        msg += " All signatures collected. Transaction approved."
        # Provide payload for MetaMask to store on-chain
        blockchain_payload = {
            "tx_id": tx_id,
            "action": "APPROVED",
            "actor_id": 0,
            "payload_hash": validation_result["transaction_hash"],
            "prev_hash": block_result.get("block", {}).get("previous_block_hash"),
            "curr_hash": block_result.get("block", {}).get("current_block_hash")
        }
    elif db_tx.status == "pending":
        missing = validation_result.get("missing_roles", [])
        if missing:
            msg += f" Awaiting signatures from: {', '.join(missing)}."
        else:
            msg += " Awaiting more signatures."
    else:
        msg += f" Transaction rejected. Reason: {validation_result.get('reason', 'Verification failure')}"

    return {
        "signature_id": sig.id,
        "transaction_id": tx_id,
        "signer_id": req.signer_id,
        "role": current_user.role,
        "timestamp": req.timestamp,
        "transaction_status": db_tx.status,
        "signatures_collected": len(current_signatures),
        "signatures_required": len(required_roles),
        "blockchain_validated": validation_result["valid"],
        "block_created": db_tx.status == "approved",
        "blockchain_payload": blockchain_payload,
        "message": msg
    }


@router.post("/{tx_id}/update", dependencies=[Depends(require_role("sender", "admin"))])
async def update_transaction(
    tx_id: int,
    data: Dict[str, Any],
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_role("sender", "admin"))
):
    """Update transaction fields (e.g., receiver account)"""
    tx = db.query(models.Transaction).filter(models.Transaction.id == tx_id).first()
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found")
    
    # Only allow updates for pending transactions
    if tx.status != "pending":
        raise HTTPException(status_code=400, detail="Cannot update completed transaction")
    
    # Update allowed fields
    if "to_account" in data:
        tx.to_account = data["to_account"]
    
    db.commit()
    return {"message": "Transaction updated successfully"}


@router.post("/{tx_id}/update-risk", dependencies=[Depends(require_role("sender", "admin"))])
async def update_transaction_risk(
    tx_id: int,
    data: Dict[str, Any],
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_role("sender", "admin"))
):
    """Update transaction risk assessment from analysis"""
    tx = db.query(models.Transaction).filter(models.Transaction.id == tx_id).first()
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found")
    
    # Only allow updates for pending transactions
    if tx.status != "pending":
        raise HTTPException(status_code=400, detail="Cannot update completed transaction")
    
    # Update risk fields
    if "risk_score" in data:
        tx.risk_score = data["risk_score"]
    if "risk_level" in data:
        tx.risk_level = data["risk_level"]
    if "required_signatures" in data:
        tx.required_signatures = data["required_signatures"]
    
    # Add audit log
    append_log(
        db,
        transaction_id=tx_id,
        action="risk_updated",
        actor_id=current_user.id,
        payload={
            "new_risk_score": tx.risk_score,
            "new_risk_level": tx.risk_level,
            "new_required_signatures": tx.required_signatures,
            "updated_by": current_user.email
        },
    )
    
    db.commit()
    return {
        "message": "Risk assessment updated",
        "risk_score": tx.risk_score,
        "risk_level": tx.risk_level,
        "required_signatures": tx.required_signatures
    }


@router.get("/{tx_id}/blockchain-payload", dependencies=[Depends(get_current_user)])
def get_blockchain_payload(tx_id: int, db: Session = Depends(get_db)):
    db_tx = db.query(models.Transaction).filter(models.Transaction.id == tx_id).first()
    if not db_tx:
        raise HTTPException(status_code=404, detail="Transaction not found")
    
    if db_tx.status != "approved":
        raise HTTPException(status_code=400, detail="Only approved transactions have blockchain payloads")

    # Prefer the persisted audit hash chain for this approved transaction.
    # This prevents MetaMask commit from failing due to signature re-validation / JSON parsing issues.
    approved_log = (
        db.query(models.AuditLog)
        .filter(models.AuditLog.transaction_id == tx_id)
        .filter(models.AuditLog.action == "approved")
        .order_by(models.AuditLog.id.desc())
        .first()
    )
    if approved_log:
        return {
            "tx_id": tx_id,
            "action": "APPROVED",
            "actor_id": 0,
            "payload_hash": approved_log.payload_hash,
            "prev_hash": approved_log.prev_hash,
            "curr_hash": approved_log.curr_hash,
        }
    
    # Re-generate the payload
    transaction_data = {
        "id": db_tx.id,
        "amount": float(db_tx.amount),
        "from_account": db_tx.from_account,
        "to_account": db_tx.to_account,
        "description": db_tx.description,
        "risk_level": db_tx.risk_level,
    }
    
    # Fallback: produce a stable payload even if signature validation fails.
    # MetaMask anchoring is used as an *audit log*, not as the source of truth for approval.
    tx_hash = signature_service.hash_transaction(transaction_data)

    # In a real system we'd look up the already created block.
    # Here we provide a deterministic payload for MetaMask.
    return {
        "tx_id": tx_id,
        "action": "APPROVED",
        "actor_id": 0,
        "payload_hash": tx_hash,
        "prev_hash": hashlib.sha256(b"genesis_block").hexdigest(), # Simplified
        "curr_hash": hashlib.sha256(str(tx_id).encode()).hexdigest() # Simplified
    }


@router.get("/{tx_id}/receipt", dependencies=[Depends(get_current_user)])
def get_transaction_receipt(tx_id: int, db: Session = Depends(get_db)):
    db_tx = db.query(models.Transaction).filter(models.Transaction.id == tx_id).first()
    if not db_tx:
        raise HTTPException(status_code=404, detail="Transaction not found")
    
    if db_tx.status != "approved":
        raise HTTPException(status_code=400, detail="Receipts are only available for COMPLETED transactions")
    
    # Try to find blockchain hash from audit log
    audit_entry = db.query(models.AuditLog).filter(
        models.AuditLog.transaction_id == tx_id,
        models.AuditLog.action == "approved"
    ).first()
    
    # Note: AuditLog does not persist the full payload JSON; it only persists hashes.
    # Use the audit hash chain as the receipt identifier.
    blockchain_hash = "N/A"
    if audit_entry:
        blockchain_hash = audit_entry.curr_hash or audit_entry.payload_hash or "N/A"

    # Return as structured data for the frontend to render a printable page
    return {
        "id": db_tx.id,
        "amount": float(db_tx.amount),
        "from_account": db_tx.from_account,
        "to_account": db_tx.to_account,
        "description": db_tx.description or "N/A",
        "status": "COMPLETED",
        "timestamp": db_tx.created_at.isoformat() if db_tx.created_at else "N/A",
        "blockchain_hash": blockchain_hash
    }


@router.get("/check-receiver/{account}", dependencies=[Depends(get_current_user)])
def check_receiver(
    account: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Check if the sender has sent money to this receiver before."""
    count = (
        db.query(models.Transaction)
        .filter(models.Transaction.creator_id == current_user.id)
        .filter(models.Transaction.to_account == account)
        .filter(models.Transaction.status == "approved")
        .count()
    )
    return {"is_new": count == 0, "count": count}


@router.get("/{tx_id}", response_model=schemas.TransactionOut, dependencies=[Depends(get_current_user)])
def get_transaction(tx_id: int, db: Session = Depends(get_db)):
    db_tx = db.query(models.Transaction).filter(models.Transaction.id == tx_id).first()
    if not db_tx:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return db_tx


@router.get("/", response_model=list[schemas.TransactionOut], dependencies=[Depends(get_current_user)])
def list_transactions(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    # Staff/Admin roles see everything
    staff_roles = ["auditor", "admin", "regulator", "manager", "teller"]
    if current_user.role.lower() in staff_roles:
        return db.query(models.Transaction).order_by(models.Transaction.id.desc()).all()
    
    # Senders see only their own transactions (matched by creator ID or from/to account email)
    return (
        db.query(models.Transaction)
        .filter(or_(
            models.Transaction.creator_id == current_user.id,
            models.Transaction.from_account == current_user.email,
            models.Transaction.to_account == current_user.email
        ))
        .order_by(models.Transaction.id.desc())
        .all()
    )


@router.get("/pending/teller", dependencies=[Depends(require_role("teller"))])
def list_pending_for_teller(db: Session = Depends(get_db)):
    """Teller sees transactions that have NO teller signatures yet."""
    try:
        # Efficiently exclude signed transactions using a subquery
        signed_subq = (
            db.query(models.Signature.transaction_id)
            .filter(models.Signature.role == "teller")
            .subquery()
        )
        
        txs = (
            db.query(models.Transaction)
            .filter(models.Transaction.status == "pending")
            .filter(~models.Transaction.id.in_(signed_subq.select()))
            .order_by(models.Transaction.id.desc())
            .all()
        )
        # Convert to dict manually to avoid pydantic issues if needed
        return txs
    except Exception as e:
        import traceback
        with open("c:\\Users\\Spoorthi Garikipati\\Desktop\\finalyear_project\\pqbank\\debug_error.log", "a") as f:
            f.write(f"[{datetime.utcnow()}] ERROR in /pending/teller: {str(e)}\n{traceback.format_exc()}\n")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/pending/manager", response_model=list[schemas.TransactionOut], dependencies=[Depends(require_role("manager"))])
def list_pending_for_manager(db: Session = Depends(get_db)):
    """Manager is the SECOND validator for MEDIUM/HIGH risk tasks (1 Teller signature)."""
    from sqlalchemy import func
    sig_count_subq = (
        db.query(models.Signature.transaction_id.label("tx_id"), func.count(models.Signature.id).label("count"))
        .group_by(models.Signature.transaction_id)
        .subquery()
    )
    signed_by_manager_subq = (
        db.query(models.Signature.transaction_id)
        .filter(models.Signature.role == "manager")
        .subquery()
    )
    
    return (
        db.query(models.Transaction)
        .join(sig_count_subq, sig_count_subq.c.tx_id == models.Transaction.id)
        .filter(models.Transaction.status == "pending")
        .filter(models.Transaction.risk_level.in_(["MEDIUM", "HIGH"]))
        .filter(sig_count_subq.c.count >= 1)
        .filter(~models.Transaction.id.in_(signed_by_manager_subq.select()))
        .order_by(models.Transaction.id.desc())
        .all()
    )


@router.get("/pending/admin", response_model=list[schemas.TransactionOut], dependencies=[Depends(require_role("admin"))])
def list_pending_for_admin(db: Session = Depends(get_db)):
    """Admin is the FINAL validator for HIGH risk tasks (2 signatures: Teller+Manager)."""
    from sqlalchemy import func
    sig_count_subq = (
        db.query(models.Signature.transaction_id.label("tx_id"), func.count(models.Signature.id).label("count"))
        .group_by(models.Signature.transaction_id)
        .subquery()
    )
    signed_by_admin_subq = (
        db.query(models.Signature.transaction_id)
        .filter(models.Signature.role == "admin")
        .subquery()
    )
    
    return (
        db.query(models.Transaction)
        .join(sig_count_subq, sig_count_subq.c.tx_id == models.Transaction.id)
        .filter(models.Transaction.status == "pending")
        .filter(func.upper(models.Transaction.risk_level) == "HIGH")
        .filter(sig_count_subq.c.count >= 2) # Must have Teller + Manager signatures
        .filter(~models.Transaction.id.in_(signed_by_admin_subq.select())) # Admin hasn't signed yet
        .order_by(models.Transaction.id.desc())
        .all()
    )


@router.get("/metrics/risk-distribution")
def risk_distribution(db: Session = Depends(get_db)):
    """Return counts for risk levels. Includes low, medium, high and high_agg (medium+high)."""
    from sqlalchemy import func

    total_low = (
        db.query(func.count(models.Transaction.id))
        .filter(func.upper(models.Transaction.risk_level) == "LOW")
        .scalar()
    ) or 0
    total_medium = (
        db.query(func.count(models.Transaction.id))
        .filter(func.upper(models.Transaction.risk_level) == "MEDIUM")
        .scalar()
    ) or 0
    total_high_only = (
        db.query(func.count(models.Transaction.id))
        .filter(func.upper(models.Transaction.risk_level) == "HIGH")
        .scalar()
    ) or 0
    return {
        "low": int(total_low),
        "medium": int(total_medium),
        "high": int(total_high_only),
        "high_agg": int(total_medium + total_high_only),
    }


@router.get("/metrics/feature-importance")
def feature_importance():
    items = risk_scorer.feature_importance()
    return {"features": [{"name": n, "importance": v} for n, v in items]}


@router.get("/{tx_id}/signatures")
def get_signatures(tx_id: int, db: Session = Depends(get_db)):
    """Return all signatures collected for a specific transaction."""
    sigs = db.query(models.Signature).filter(models.Signature.transaction_id == tx_id).all()
    # Serialize to match what the frontend expects
    return [
        {
            "id": s.id,
            "role": s.role,
            "signer_id": s.signer_id,
            "timestamp": s.timestamp,
            "transaction_hash": s.transaction_hash
        }
        for s in sigs
    ]
@router.post("/{tx_id}/complete", dependencies=[Depends(get_current_user)])
def complete_transaction(tx_id: int, db: Session = Depends(get_db)):
    """Mark a transaction as COMPLETED after blockchain anchoring."""
    tx = db.query(models.Transaction).filter(models.Transaction.id == tx_id).first()
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found")
    
    tx.status = "completed"
    db.commit()
    
    # Add audit log
    append_log(
        db,
        transaction_id=tx_id,
        action="finalized_on_chain",
        payload={"status": "completed"}
    )
    
    print(f"✅ TX #{tx_id} marked as COMPLETED in DB.")
    return {"message": "Transaction marked as completed"}
