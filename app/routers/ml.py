from __future__ import annotations
from typing import Any, Dict, List
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
import numpy as np

from ..database import get_db
from .. import models
from ..services.ml_risk import risk_scorer

router = APIRouter(prefix="/ml", tags=["ml"])


@router.get("/status")
def get_model_status():
    """Get the current best model info and hashes from model_version.json."""
    from pathlib import Path
    import json
    path = Path("models/model_version.json")
    if path.exists():
        with open(path, "r") as f:
            return json.load(f)
    return {"status": "no_model_trained"}


@router.post("/train")
def train_model(samples: List[Dict[str, Any]]):
    """Train RandomForest + IsolationForest from provided labeled samples.
    Each sample must include: amount, frequency, sender_age, receiver_age, cross_bank,
    time_of_day, hist_reject_rate, and label in {low, medium, high}.
    """
    result = risk_scorer.train(samples)
    return result


@router.post("/train/synthetic")
def train_synthetic(count: int = Query(1000, ge=100, le=20000), seed: int = 42):
    """Generate a synthetic dataset and train models. Useful to bootstrap quickly."""
    rng = np.random.default_rng(seed)
    samples: List[Dict[str, Any]] = []
    for _ in range(count):
        amount = float(rng.lognormal(mean=11, sigma=1.0))  # skewed amounts
        frequency = float(max(0, rng.normal(5, 3)))
        sender_age = int(np.clip(rng.normal(8, 5), 0, 40))  # years as customer
        receiver_age = int(np.clip(rng.normal(6, 5), 0, 40))
        cross_bank = int(rng.uniform() < 0.35)
        time_of_day = int(rng.integers(0, 24))
        hist_reject_rate = float(np.clip(rng.beta(2, 10), 0, 1))
        # Label heuristics
        risk = 0
        if amount >= 200_000 or hist_reject_rate > 0.5 or (cross_bank and amount > 150_000):
            risk = 2
        elif amount >= 50_000 or cross_bank or frequency > 10 or time_of_day in (0,1,2,3):
            risk = 1
        # Map to labels
        label = ['low', 'medium', 'high'][risk]
        samples.append({
            'amount': amount,
            'frequency': frequency,
            'sender_age': sender_age,
            'receiver_age': receiver_age,
            'cross_bank': cross_bank,
            'time_of_day': time_of_day,
            'hist_reject_rate': hist_reject_rate,
            'label': label,
        })
    return train_model(samples)


@router.post("/predict")
def predict(features: Dict[str, Any]):
    """Return risk score/level, anomaly signal, and approvals recommendation."""
    score, level = risk_scorer.score(features)
    anom_score, is_anom = risk_scorer.anomaly(features)
    approvals = risk_scorer.recommend_approvals(level, is_anom)
    return {
        'risk_score': score,
        'risk_level': level,
        'anomaly_score': anom_score,
        'is_anomaly': is_anom,
        'approvals_required': approvals,
    }


@router.get("/feature-importance")
def feature_importance():
    items = risk_scorer.feature_importance()
    return {'features': [{'name': n, 'importance': v} for n, v in items]}


@router.get("/risk-histogram")
def risk_histogram(db: Session = Depends(get_db), bins: int = Query(10, ge=5, le=50)):
    """Histogram of risk_score from stored transactions."""
    scores = [float(x[0]) for x in db.query(models.Transaction.risk_score).filter(models.Transaction.risk_score != None).all()]  # noqa: E711
    if not scores:
        return {'bins': [], 'counts': []}
    hist, edges = np.histogram(scores, bins=bins, range=(0.0, 1.0))
    return {
        'bins': [float(e) for e in edges.tolist()],
        'counts': [int(c) for c in hist.tolist()],
    }
