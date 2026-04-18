from fastapi import APIRouter, UploadFile, File, Depends, HTTPException
from sqlalchemy.orm import Session
from ..database import get_db
from .. import models, schemas
from ..services.scam import decode_qr, detect_scam, calculate_graph_fraud_score, calculate_receiver_reputation
from .auth import get_current_user
import json
import networkx as nx
from math import log1p

router = APIRouter(prefix="/scam", tags=["scam"])

@router.post("/upload-qr", dependencies=[Depends(get_current_user)])
async def upload_qr(file: UploadFile = File(...), db: Session = Depends(get_db)):
    if file.content_type and not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image")
    content = await file.read()
    result = decode_qr(content)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error", "Failed to decode QR"))
    
    receiver_account = result.get("receiver", "")
    
    # 1. Receiver Reputation Risk
    rep = calculate_receiver_reputation(db, receiver_account) if receiver_account else {"score": 0, "risk": 0.8}
    rep_score = max(0, min(1, 1.0 - rep["risk"]))  # Convert risk to reputation (inverted)
    
    # 2. NLP Scam Probability from raw QR data
    import urllib.parse
    qr_data = result.get("raw_data", "")
    clean_data = urllib.parse.unquote(qr_data.replace('+', ' '))
    scam_prob = detect_scam(clean_data)
    
    # 3. Graph Fraud/Anomaly Risk
    graph_risk = calculate_graph_fraud_score(db, receiver_account) if receiver_account else 0.0
    
    # Final AI Verdict
    is_suspicious = False
    
    # Conditions for flagging QR code:
    # - If reputation risk is very high
    # - If graph anomaly detected
    # - If NLP flags message text inside QR (e.g. UPI memos asking for false fees)
    if rep["risk"] >= 0.7 or graph_risk >= 0.5 or scam_prob >= 0.6:
        is_suspicious = True
        
    return {
        "decoded_data": qr_data,
        "receiver_account": receiver_account,
        "amount": result.get("amount"),
        "reputation_score": rep_score,
        "is_suspicious": is_suspicious,
        "scam_probability": scam_prob,
        "graph_risk": graph_risk,
        "reputation_risk": rep["risk"]
    }

@router.post("/check-message", dependencies=[Depends(get_current_user)])
def check_message(payload: dict):
    message = payload.get("message", "")
    prob = detect_scam(message)
    return {"scam_probability": prob, "is_scam": prob > 0.7}

@router.get("/graph", dependencies=[Depends(get_current_user)])
def get_graph(db: Session = Depends(get_db)):
    # Build NetworkX graph from recent transactions
    tx_limit = 500
    txs = db.query(models.Transaction).order_by(models.Transaction.id.desc()).limit(tx_limit).all()
    
    G = nx.DiGraph()
    tx_meta = {} # Store metadata per node (category counts)
    
    def get_category(desc):
        d = (desc or "").upper()
        if any(w in d for w in ["FOOD", "ZOMATO", "SWIGGY", "RESTAURANT", "DINNER", "LUNCH", "CAFE", "GROCERY"]): return "FOOD"
        if any(w in d for w in ["UBER", "OLA", "RAPIDO", "TRANS", "TAXI", "CAB", "FUEL", "PETROL", "METRO"]): return "TRANSPORT"
        if any(w in d for w in ["MART", "SHOP", "STORE", "MALL", "AMAZON", "FLIPKART", "RETAIL", "MARKET"]): return "MART"
        if any(w in d for w in ["FINANCE", "BANK", "LOAN", "INVEST", "STOCK", "EMI", "BILL", "RENT", "SALARY"]): return "FINANCE"
        return "PERSONAL"

    for tx in txs:
        G.add_edge(tx.from_account, tx.to_account, weight=tx.amount, status=tx.status)
        
        # Track categories for receivers
        cat = get_category(tx.description)
        for acc in [tx.from_account, tx.to_account]:
            if acc not in tx_meta: tx_meta[acc] = {"FOOD": 0, "TRANSPORT": 0, "MART": 0, "FINANCE": 0, "PERSONAL": 0}
            tx_meta[acc][cat] += 1
        
    # Calculate PageRank
    try: pr = nx.pagerank(G, alpha=0.85)
    except: pr = {node: 0.0 for node in G.nodes()}

    max_pr = max(pr.values()) if pr else 0.0
    
    # Identify large components (Syndicate detection candidate)
    undirected = G.to_undirected()
    components = list(nx.connected_components(undirected))
    syndicate_nodes = set()
    for c in components:
        if len(c) > 6: # Large clusters are more suspicious
            syndicate_nodes.update(c)
        
    nodes = []
    for node in G.nodes():
        # Determine primary category
        meta = tx_meta.get(node, {"PERSONAL": 1})
        category = max(meta, key=meta.get)
        
        in_degree = int(G.in_degree(node))
        distinct_in = 0
        try: distinct_in = len(set([u for u, _ in G.in_edges(node)]))
        except: distinct_in = in_degree

        pr_norm = (float(pr.get(node, 0.0)) / float(max_pr)) if max_pr else 0.0
        pr_norm = max(0.0, min(1.0, pr_norm))

        # Risk Rating Logic
        color = "green"
        node_type = "user"
        
        # Check receiver stats for previous fraud reports
        receiver_data = db.query(models.Receiver).filter(models.Receiver.receiver_id == node).first()
        reports = receiver_data.fraud_reports if receiver_data else 0

        if reports > 0 or pr_norm > 0.45 or distinct_in >= 8:
            color = "red"
            node_type = "suspicious_receiver"
        elif pr_norm > 0.18 or distinct_in >= 4 or node in syndicate_nodes:
            color = "amber"
            node_type = "monitored_node"

        nodes.append({
            "id": node,
            "pagerank": pr_norm,
            "in_degree": in_degree,
            "distinct_senders": distinct_in,
            "color": color,
            "type": node_type,
            "category": category,
            "is_syndicate": node in syndicate_nodes,
            "group": 1 if color == "green" else (2 if color == "amber" else 3)
        })
        
    edges = [{"source": u, "target": v, "weight": float(d.get("weight", 0) or 0)} for u, v, d in G.edges(data=True)]
    
    return {"nodes": nodes, "links": edges}
