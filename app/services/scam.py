import logging
import joblib
from pathlib import Path
import urllib.parse
from sqlalchemy.orm import Session
from ..models import Transaction, Receiver

try:
    import networkx as nx
    NX_AVAILABLE = True
except Exception:
    NX_AVAILABLE = False

import numpy as np
import sys
import os

try:
    import cv2
    CV2_AVAILABLE = True
except Exception as e:
    CV2_AVAILABLE = False

try:
    from pyzbar.pyzbar import decode as zbar_decode
    PYZBAR_AVAILABLE = True
except Exception:
    PYZBAR_AVAILABLE = False

BASE_DIR = Path(__file__).resolve().parents[2]
SCAM_MODEL_PATH = BASE_DIR / "models" / "scam_model.pkl"

def log_debug(msg):
    with open("detect_scam_debug.log", "a") as f:
        f.write(f"[{sys.executable}] {msg}\n")

try:
    if not SCAM_MODEL_PATH.exists():
         log_debug(f"Scam model file NOT FOUND at: {SCAM_MODEL_PATH}")
    scam_model = joblib.load(SCAM_MODEL_PATH)
    log_debug(f"Loaded scam model from {SCAM_MODEL_PATH}")
except Exception as e:
    log_debug(f"Failed to load scam model: {e}")
    scam_model = None

def detect_scam(message: str) -> float:
    """
    Hybrid Scam Detector:
    1. Uses pre-trained ML model (scam_model.pkl).
    2. Fallback / Reinforcement via Keyword & Pattern matching for common scam templates.
    """
    if not message or not message.strip():
        return 0.0
    
    message_clean = message.lower().strip()
    prob = 0.0
    
    # 1. ML Model Inference
    if scam_model is not None:
        try:
            prob = float(scam_model.predict_proba([message])[0][1])
            log_debug(f"ML Inference: {message[:20]}... -> {prob}")
        except Exception as e:
            log_debug(f"ML Inference Error: {e}")
            prob = 0.0
            
    # 1a. If model is low or missing, check common patterns
    # (High confidence keywords directly increase the probability)
    scam_patterns = [
        # Phishing / Fraudulent Urgency
        (r"(kyc|account|bank|kyc update|verify).*(suspended|blocked|expired|urgent|update)", 0.85),
        (r"(unusual|suspicious|unauthorized).*(activity|login|login attempt|access)", 0.75),
        (r"(action|immediate).*(required|requested|needed)", 0.65),
        (r"(bank|account).*(locked|disabled|frozen)", 0.90),
        
        # Financial Scams / Lures
        (r"(lucky|lottery|winner|prize|gift|reward|cashback|points|won).*(won|won ₹|received|exclusive|claim)", 0.80),
        (r"(amazon|flipkart|phonepe|gpay|paytm).*(reward|voucher|scratch card|gift card)", 0.70),
        (r"(earn|money|salary|work from home|part time|earn money).*(easy|daily|₹|per day|telegram)", 0.90),
        (r"(loan|personal loan|instant loan).*(approved|credited|available|pre-approved)", 0.65),
        (r"(refund|income tax|tax refund).*(credited|available|link)", 0.75),
        
        # Identity Theft / Social Engineering
        (r"(otp|password|pin|cvv|secret).*(share|verification|provide|send|required)", 0.98),
        (r"(verification|verify).*(link|click here|visit)", 0.75),
        (r"(telegram|whatsapp).*(join|group|contact|task|salary|bonus|message|payment)", 0.92),
        (r"(job|offer|interview).*(salary|work|part-time|telegram|earn)", 0.95),
        
        # Technical Support Scams
        (r"(tech|support|microsoft|apple|google|customer care).*(issue|error|hacked|danger|virus)", 0.70),
        
        # Cryptocurrency / Investment
        (r"(crypto|bitcoin|investment|doubling|invest|stocks).*(profit|guaranteed|safe|returns)", 0.95),
        (r"(whatsapp|telegram|signal).*(group|join|invest|leak|insider|profit)", 0.85),

        # Courier / Delivery Scams
        (r"(telegram|whatsapp|task|easy money|urgent help)", 0.50),
        (r"(fedex|courier|delivery|dhl|track).*(held|customs|payment|address|issue)", 0.85)
    ]
    
    import re
    p_score = 0.0
    for pattern, weight in scam_patterns:
        if re.search(pattern, message_clean):
            # If multiple patterns match, we boost the score
            if p_score > 0:
                p_score = min(p_score + (weight * 0.2), 0.98) # Combined boost
            else:
                p_score = weight
            
    # Combine scores: Take the maximum or weighted average
    # We prioritize the high-confidence patterns if they match
    final_prob = max(prob, p_score)
    
    # Boost probability if multiple high-risk keywords are present
    boost_keywords = ["urgent", "immediately", "congratulations", "winner", "reward", "verify", "suspend", "block", "share otp", "kyc"]
    hits = sum(1 for kw in boost_keywords if kw in message_clean)
    if hits >= 2:
        final_prob = min(0.99, final_prob + (hits * 0.05))

    log_debug(f"Final Hybrid Result: {message[:20]}... -> {final_prob}")
    return float(final_prob)

def decode_qr(image_bytes: bytes) -> dict:
    if not (CV2_AVAILABLE or PYZBAR_AVAILABLE):
        return {"success": False, "error": "No QR decoding libraries available (OpenCV or pyzbar). Please install them."}
    
    qr_data = None
    try:
        # Try OpenCV First if available
        if CV2_AVAILABLE:
            np_arr = np.frombuffer(image_bytes, np.uint8)
            img = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
            
            detector = cv2.QRCodeDetector()
            qr_data, pts, _ = detector.detectAndDecode(img)
            
            if not qr_data:
                # Fallback for blurry/complex QRs - simple thresholding
                gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                _, thresh = cv2.threshold(gray, 128, 255, cv2.THRESH_BINARY)
                qr_data, _, _ = detector.detectAndDecode(thresh)
        
        # Try Pyzbar if OpenCV failed or if OpenCV is not available
        if not qr_data and PYZBAR_AVAILABLE:
            from PIL import Image
            import io
            pill_img = Image.open(io.BytesIO(image_bytes))
            decoded_objects = zbar_decode(pill_img)
            if decoded_objects:
                qr_data = decoded_objects[0].data.decode('utf-8')
                
        if not qr_data:
            return {"success": False, "error": "No QR code found or could not be decoded."}
            
        result = {"success": True, "raw_data": qr_data, "amount": 0.0, "receiver": ""}
        
        if "pay?pa=" in qr_data.lower() or "pa=" in qr_data:
            parsed = urllib.parse.urlparse(qr_data)
            params = urllib.parse.parse_qs(parsed.query)
            if "pa" in params:
                result["receiver"] = params["pa"][0]
            if "am" in params:
                try: result["amount"] = float(params["am"][0])
                except Exception: pass
        else:
            result["receiver"] = qr_data
            
        return result
    except Exception as e:
        import traceback
        logging.error(f"Error decoding QR: {e}\n{traceback.format_exc()}")
        return {"success": False, "error": str(e)}

def calculate_graph_fraud_score(db: Session, receiver_account: str) -> float:
    """
    If receiver node receives transactions from many unique senders: 
    mark node suspicious and increase GraphFraudScore.
    """
    if not receiver_account:
        return 0.0

    # Multi-victim collector heuristic: many unique senders paying same receiver
    txs = db.query(Transaction.from_account).filter(Transaction.to_account == receiver_account).all()
    if not txs:
        return 0.0
    unique_senders = len(set([tx[0] for tx in txs]))
    collector_score = min(unique_senders / 5.0, 1.0)

    # PageRank-based centrality for scam network collection
    pr_score = 0.0
    if NX_AVAILABLE:
        try:
            recent = db.query(Transaction).order_by(Transaction.id.desc()).limit(500).all()
            G = nx.DiGraph()
            for t in recent:
                G.add_edge(t.from_account, t.to_account, weight=float(t.amount or 0.0))
            if G.number_of_nodes() > 0:
                pr = nx.pagerank(G, alpha=0.85)
                max_pr = max(pr.values()) if pr else 0.0
                if max_pr > 0:
                    pr_score = float(pr.get(receiver_account, 0.0)) / float(max_pr)
                    pr_score = max(0.0, min(1.0, pr_score))
        except Exception:
            pr_score = 0.0

    score = (0.6 * collector_score) + (0.4 * pr_score)
    return max(0.0, min(1.0, float(score)))


def _recompute_receiver_reputation(rec: Receiver) -> float:
    # reputation_score = 0.5 * total_transactions - 0.3 * fraud_reports + 0.2 * account_age_days
    return (0.5 * (rec.total_transactions or 0)) - (0.3 * (rec.fraud_reports or 0)) + (0.2 * (rec.account_age_days or 0))


def upsert_receiver_on_success(db: Session, receiver_account: str) -> None:
    if not receiver_account:
        return
    rec = db.query(Receiver).filter(Receiver.receiver_id == receiver_account).first()
    if not rec:
        rec = Receiver(receiver_id=receiver_account, total_transactions=0, fraud_reports=0, account_age_days=30)
        db.add(rec)
        db.flush()

    rec.total_transactions = int(rec.total_transactions or 0) + 1
    rec.reputation_score = float(_recompute_receiver_reputation(rec))
    db.flush()


def upsert_receiver_on_fraud_report(db: Session, receiver_account: str) -> None:
    if not receiver_account:
        return
    rec = db.query(Receiver).filter(Receiver.receiver_id == receiver_account).first()
    if not rec:
        rec = Receiver(receiver_id=receiver_account, total_transactions=0, fraud_reports=0, account_age_days=30)
        db.add(rec)
        db.flush()

    rec.fraud_reports = int(rec.fraud_reports or 0) + 1
    rec.reputation_score = float(_recompute_receiver_reputation(rec))
    db.flush()

def calculate_receiver_reputation(db: Session, receiver_account: str) -> dict:
    rec = db.query(Receiver).filter(Receiver.receiver_id == receiver_account).first()
    if not rec:
        return {"score": 0.0, "risk": 0.8} # High risk (0.8) for unknown receiver
    
    # reputation_score = 0.5 * total_transactions - 0.3 * fraud_reports + 0.2 * account_age_days
    # If reputation_score is below threshold: increase risk score
    score = (0.5 * rec.total_transactions) - (0.3 * rec.fraud_reports) + (0.2 * rec.account_age_days)
    
    # High reputation score = low risk. 
    # Let's say threshold is 10.
    risk = max(0.0, min(1.0, (10 - score) / 10.0))
    if score < 5:
        risk = max(risk, 0.7)
        
    # Keep stored reputation_score aligned (best-effort, safe no-op if commit happens later)
    try:
        rec.reputation_score = float(score)
        db.flush()
    except Exception:
        pass

    return {"score": float(score), "risk": float(risk)}
