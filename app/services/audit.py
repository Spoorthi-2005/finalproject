import json
import hashlib
from datetime import datetime
from sqlalchemy.orm import Session
from ..models import AuditLog
from .blockchain import chain


def _sha256_hex(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def latest_hash(db: Session) -> str:
    last = db.query(AuditLog).order_by(AuditLog.id.desc()).first()
    return last.curr_hash if last else "GENESIS"


def append_log(db: Session, *, transaction_id: int, action: str, actor_id: int | None, payload: dict) -> AuditLog:
    prev = latest_hash(db)
    payload_str = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    payload_hash = _sha256_hex(payload_str)
    now_iso = datetime.utcnow().isoformat()
    curr_material = f"{prev}|{action}|{actor_id}|{transaction_id}|{payload_hash}|{now_iso}"
    curr_hash = _sha256_hex(curr_material)

    log = AuditLog(
        transaction_id=transaction_id,
        action=action,
        actor_id=actor_id,
        payload_hash=payload_hash,
        prev_hash=prev,
        curr_hash=curr_hash,
    )
    db.add(log)
    db.commit()
    db.refresh(log)

    # Best-effort on-chain append (Ganache/MetaMask integration). Safe to ignore if unavailable.
    try:
        chain.append_log(
            tx_id=transaction_id,
            action=action,
            actor_id=actor_id,
            payload_hash=payload_hash,
            prev_hash=prev,
            curr_hash=curr_hash,
        )
    except Exception:
        pass
    return log
