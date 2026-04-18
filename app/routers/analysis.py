from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import Dict, Any
import numpy as np
import pandas as pd
from pathlib import Path
import joblib
import sys

from ..database import get_db
from ..models import Transaction, Receiver
from ..services import ml_risk, scam
from ..routers.auth import require_role

router = APIRouter(tags=["analysis"])

# Try to import ML models
try:
    import xgboost as xgb
    XGBOOST_AVAILABLE = True
except ImportError:
    XGBOOST_AVAILABLE = False

BASE_DIR = Path(__file__).resolve().parent.parent.parent
MODEL_PATH = BASE_DIR / 'models' / 'best_model.pkl'

print(f"[Analysis] Initializing with BASE_DIR: {BASE_DIR}")
print(f"[Analysis] Expected MODEL_PATH: {MODEL_PATH}")

# Load models lazily
_models_cache = {}

def get_models():
    """Load all ML models for risk analysis"""
    global _models_cache
    if not _models_cache:
        try:
            # Load the main model payload
            if not MODEL_PATH.exists():
                print(f"[Analysis] WARNING: Model path {MODEL_PATH} does not exist. Using fallback.")
                _models_cache = {"error": "Model file not found"}
                return _models_cache

            payload = joblib.load(MODEL_PATH)
            main_model = payload.get('model')
            scaler = payload.get('scaler')
            features = payload.get('features', [])
            
            # For demo purposes, we'll simulate different models
            # In production, you'd have separate model files
            _models_cache = {
                'random_forest': {
                    'model': main_model,
                    'scaler': scaler,
                    'features': features,
                    'type': 'RandomForestClassifier'
                },
                'logistic_regression': {
                    'model': main_model,  # Using same model for demo
                    'scaler': scaler,
                    'features': features,
                    'type': 'LogisticRegression'
                },
                'gradient_boosting': {
                    'model': main_model,  # Using same model for demo
                    'scaler': scaler,
                    'features': features,
                    'type': 'GradientBoostingClassifier'
                }
            }
            
            # Add XGBoost if available
            if XGBOOST_AVAILABLE and hasattr(main_model, 'feature_importances_'):
                _models_cache['xgboost'] = {
                    'model': main_model,  # Using same model for demo
                    'scaler': scaler,
                    'features': features,
                    'type': 'XGBClassifier'
                }
                
        except Exception as e:
            import traceback
            print(f"[Analysis] CRITICAL: Error loading models: {e}")
            traceback.print_exc()
            _models_cache = {"error": str(e)}
    
    return _models_cache

def prepare_features(tx_data: Dict[str, Any]) -> Dict[str, Any]:
    """Prepare features for ML models from transaction data"""
    features = {
        'amount': float(tx_data.get('amount', 0)),
        'frequency_24h': float(tx_data.get('frequency_24h', 2)),  # Default value
        'velocity_score': float(tx_data.get('velocity_score', 0.1)),
        'location_distance': float(tx_data.get('location_distance', 50)),
        'geo_location_score': float(tx_data.get('geo_location_score', 0.1)),
        'device_changed': int(tx_data.get('device_changed', 0)),
        'behavior_score': float(tx_data.get('behavior_score', 0.5)),
        'transaction_frequency_24h': float(tx_data.get('frequency_24h', 2)),
        'time_of_day': float(tx_data.get('time_of_day', 12)),
        'day_of_week': int(tx_data.get('day_of_week', 3)),
        'account_age_days': float(tx_data.get('account_age_days', 365)),
        'previous_fraud_count': int(tx_data.get('previous_fraud_count', 0)),
    }
    return features

@router.post("/model-risk")
async def compute_model_risk(
    data: Dict[str, Any],
    db: Session = Depends(get_db),
    current_user = Depends(require_role("sender", "teller", "manager", "admin"))
):
    """Compute ML model risk for a transaction"""
    tx_id = data.get('tx_id')
    model_name = data.get('model')
    
    if not tx_id or not model_name:
        raise HTTPException(status_code=400, detail="tx_id and model are required")
    
    models = get_models()
    if "error" in models:
        raise HTTPException(status_code=500, detail=f"Model subsystem is broken: {models['error']}")
        
    if model_name not in models:
        available = list(models.keys())
        raise HTTPException(status_code=400, detail=f"Model {model_name} not available. Available: {available}")
    
    # Get transaction data
    tx = db.query(Transaction).filter(Transaction.id == tx_id).first()
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found")
    
    # Prepare features
    features = prepare_features({
        'amount': tx.amount,
        'frequency_24h': 2,  # Default - would come from user behavior tracking
        'velocity_score': 0.1,
        'location_distance': 50,
        'geo_location_score': 0.1,
        'device_changed': 0,
        'behavior_score': 0.5,
        'time_of_day': 12,
        'day_of_week': 3,
        'account_age_days': 365,
        'previous_fraud_count': 0,
    })
    
    # Get model components
    model_info = models[model_name]
    model = model_info['model']
    scaler = model_info['scaler']
    feature_columns = model_info['features']
    
    try:
        # Prepare data for prediction
        df = pd.DataFrame([features])
        
        # Ensure all required columns are present
        for col in feature_columns:
            if col not in df.columns:
                df[col] = 0
        
        df = df[feature_columns]
        
        # Scale features
        if scaler:
            scaled_data = scaler.transform(df)
        else:
            scaled_data = df.values
        
        # Get prediction probability
        if hasattr(model, 'predict_proba'):
            probability = float(model.predict_proba(scaled_data)[0][1])
        else:
            # Fallback for models without probability
            prediction = int(model.predict(scaled_data)[0])
            probability = float(prediction)
        
        # Determine risk level
        if probability < 0.3:
            level = "LOW"
        elif probability < 0.7:
            level = "MEDIUM"
        else:
            level = "HIGH"
        
        return {
            "model": model_name,
            "probability": probability,
            "level": level,
            "features_used": feature_columns[:5]  # Show first 5 features for transparency
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Model inference failed: {str(e)}")

@router.post("/reputation")
async def compute_reputation(
    data: Dict[str, Any],
    db: Session = Depends(get_db),
    current_user = Depends(require_role("sender", "teller", "manager", "admin"))
):
    """Compute receiver reputation score"""
    receiver = data.get('receiver')
    
    if not receiver:
        raise HTTPException(status_code=400, detail="Receiver account is required")
    
    try:
        # Use existing scam.py function
        result = scam.calculate_receiver_reputation(db, receiver)
        
        # Add additional analysis
        rec = db.query(Receiver).filter(Receiver.receiver_id == receiver).first()
        
        if rec:
            # Calculate additional metrics
            total_tx = rec.total_transactions or 0
            fraud_reports = rec.fraud_reports or 0
            account_age = rec.account_age_days or 0
            
            # Risk factors
            fraud_rate = fraud_reports / max(total_tx, 1)
            trust_factor = min(account_age / 365, 1.0)  # Normalize to 0-1
            
            # Final reputation score (0-10 scale, higher is better)
            reputation_score = (0.5 * total_tx) - (0.3 * fraud_reports) + (0.2 * account_age)
            
            # Convert to risk (0-1, higher is riskier)
            risk_score = max(0.0, min(1.0, (10 - reputation_score) / 10.0))
            
            return {
                "receiver": receiver,
                "score": reputation_score,
                "risk": risk_score,
                "total_transactions": total_tx,
                "fraud_reports": fraud_reports,
                "fraud_rate": fraud_rate,
                "account_age_days": account_age,
                "trust_factor": trust_factor
            }
        else:
            # Unknown receiver - high risk
            return {
                "receiver": receiver,
                "score": 0.0,
                "risk": 0.8,  # High risk for unknown
                "total_transactions": 0,
                "fraud_reports": 0,
                "fraud_rate": 0.0,
                "account_age_days": 0,
                "trust_factor": 0.0,
                "note": "Unknown receiver - high risk"
            }
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Reputation computation failed: {str(e)}")

@router.post("/scam")
async def analyze_scam_message(
    data: Dict[str, Any],
    current_user = Depends(require_role("sender", "teller", "manager", "admin"))
):
    """Analyze message for scam indicators"""
    message = data.get('message', '').strip()
    
    if not message:
        raise HTTPException(status_code=400, detail="Message is required")
    
    try:
        # Use existing scam detection
        probability = scam.detect_scam(message)
        
        # Determine verdict
        if probability < 0.3:
            verdict = "SAFE"
        elif probability < 0.7:
            verdict = "SUSPICIOUS"
        else:
            verdict = "SCAM"
        
        # Extract key indicators
        indicators = []
        message_lower = message.lower()
        
        scam_keywords = [
            'urgent', 'immediate', 'verify', 'suspend', 'block', 'otp', 'password',
            'kyc', 'prize', 'winner', 'lottery', 'reward', 'refund', 'loan'
        ]
        
        for keyword in scam_keywords:
            if keyword in message_lower:
                indicators.append(keyword)
        
        return {
            "message": message[:100] + "..." if len(message) > 100 else message,
            "probability": probability,
            "verdict": verdict,
            "indicators": indicators[:5],  # Show top 5 indicators
            "confidence": "HIGH" if probability > 0.8 or probability < 0.2 else "MEDIUM"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Scam analysis failed: {str(e)}")

@router.post("/pagerank")
async def compute_pagerank(
    data: Dict[str, Any],
    db: Session = Depends(get_db),
    current_user = Depends(require_role("sender", "teller", "manager", "admin"))
):
    """Compute PageRank score for receiver"""
    receiver = data.get('receiver')
    
    if not receiver:
        raise HTTPException(status_code=400, detail="Receiver account is required")
    
    try:
        # Use existing graph fraud score function which includes PageRank
        graph_score = scam.calculate_graph_fraud_score(db, receiver)
        
        # Get additional network metrics
        recent_txs = db.query(Transaction).filter(
            Transaction.to_account == receiver
        ).order_by(Transaction.id.desc()).limit(100).all()
        
        # Network metrics
        unique_senders = len(set(tx.from_account for tx in recent_txs))
        total_amount = sum(float(tx.amount or 0) for tx in recent_txs)
        avg_tx_amount = total_amount / len(recent_txs) if recent_txs else 0
        
        # Determine network position
        if unique_senders > 20:
            position = "Hub (High Centrality)"
        elif unique_senders > 5:
            position = "Connector"
        elif unique_senders > 1:
            position = "Peripheral"
        else:
            position = "Isolated"
        
        # PageRank-like score (0-1)
        pagerank_score = min(unique_senders / 20.0, 1.0) * 0.7 + graph_score * 0.3
        
        return {
            "receiver": receiver,
            "score": pagerank_score,
            "graph_fraud_score": graph_score,
            "unique_senders": unique_senders,
            "total_transactions": len(recent_txs),
            "total_amount": total_amount,
            "average_amount": avg_tx_amount,
            "position": position
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PageRank computation failed: {str(e)}")

@router.post("/final-risk")
async def compute_final_risk(
    data: Dict[str, Any],
    current_user = Depends(require_role("sender", "teller", "manager", "admin"))
):
    """Compute final combined risk score"""
    components = data.get('components', {})
    
    required_components = ['ml_risk', 'reputation_risk', 'scam_risk', 'pagerank_score']
    missing = [c for c in required_components if c not in components]
    
    if missing:
        raise HTTPException(status_code=400, detail=f"Missing components: {missing}")
    
    try:
        # Extract component scores
        ml_risk = float(components['ml_risk'])
        reputation_risk = float(components['reputation_risk'])
        scam_risk = float(components['scam_risk'])
        pagerank_score = float(components['pagerank_score'])
        
        # Final risk formula: RS = w1*P(fraud) + w2*AnomalyScore + w3*(1-Rep(R)) + w4*PR(R)
        w1, w2, w3, w4 = 0.35, 0.20, 0.25, 0.20
        
        final_risk = (w1 * ml_risk) + (w2 * scam_risk) + (w3 * reputation_risk) + (w4 * pagerank_score)
        
        # Determine risk level
        if final_risk < 0.3:
            risk_level = "LOW"
            required_signatures = 1
        elif final_risk < 0.7:
            risk_level = "MEDIUM"
            required_signatures = 2
        else:
            risk_level = "HIGH"
            required_signatures = 3
        
        # Component contributions
        contributions = {
            "ml_model": round(w1 * ml_risk * 100, 2),
            "reputation": round(w3 * reputation_risk * 100, 2),
            "scam_detection": round(w2 * scam_risk * 100, 2),
            "network_analysis": round(w4 * pagerank_score * 100, 2)
        }
        
        return {
            "final_risk_score": final_risk,
            "risk_level": risk_level,
            "required_signatures": required_signatures,
            "components": {
                'ml_risk': float(round(ml_risk, 4)),
                'reputation_risk': float(round(reputation_risk, 4)),
                'scam_risk': float(round(scam_risk, 4)),
                'pagerank_score': float(round(pagerank_score, 4))
            },
            "contributions": contributions,
            "weights": {"w1": w1, "w2": w2, "w3": w3, "w4": w4},
            "signature_workflow": {
                "LOW": "Teller approval only",
                "MEDIUM": "Teller + Manager approval",
                "HIGH": "Teller + Manager + Admin approval"
            }[risk_level]
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Final risk computation failed: {str(e)}")
