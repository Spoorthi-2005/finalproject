from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session
from ..database import get_db
from .. import models, schemas

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("/{tx_id}", response_model=list[schemas.AuditLogOut])
def get_audit_for_tx(tx_id: int, db: Session = Depends(get_db)):
    logs = (
        db.query(models.AuditLog)
        .filter(models.AuditLog.transaction_id == tx_id)
        .order_by(models.AuditLog.id.asc())
        .all()
    )
    return logs


@router.get("/export/{tx_id}")
def export_audit_csv(tx_id: int, db: Session = Depends(get_db)):
    rows = (
        db.query(models.AuditLog)
        .filter(models.AuditLog.transaction_id == tx_id)
        .order_by(models.AuditLog.id.asc())
        .all()
    )
    # Build CSV
    header = "id,transaction_id,action,actor_id,payload_hash,prev_hash,curr_hash\n"
    lines = [header]
    for r in rows:
        lines.append(
            f"{r.id},{r.transaction_id},{r.action},{r.actor_id or ''},{r.payload_hash},{r.prev_hash},{r.curr_hash}\n"
        )
    csv_data = "".join(lines)
    return Response(content=csv_data, media_type="text/csv")
