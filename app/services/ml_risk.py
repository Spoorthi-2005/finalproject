from __future__ import annotations
import os
import math
import json
from typing import Tuple, Dict, Any
from pathlib import Path

# Try to import ML dependencies, but don't fail if they're not available
try:
    import joblib
    import pandas as pd
    import numpy as np
    ML_AVAILABLE = True
except ImportError:
    ML_AVAILABLE = False
    print("ML dependencies not available - using fallback risk assessment")

BASE_DIR = Path(__file__).resolve().parents[2]
MODEL_PATH = BASE_DIR / 'models' / 'best_model.pkl'

class RiskScorer:
    def __init__(self) -> None:
        self.model = None
        self.scaler = None
        self.iso_forest = None
        self.feature_columns = None
        if ML_AVAILABLE:
            self._load_model()
        else:
            print("ML Engine: Fallback Mode (No ML dependencies)")

    def _load_model(self):
        if not ML_AVAILABLE:
            return
        try:
            if MODEL_PATH.exists():
                payload = joblib.load(MODEL_PATH)
                self.model = payload.get('model')
                self.scaler = payload.get('scaler')
                self.iso_forest = payload.get('iso_forest')
                self.feature_columns = payload.get('features')
                print(f"Loaded ML Engine: {type(self.model).__name__}")
            else:
                print("ML model file not found - using fallback")
        except Exception as e:
            print(f"Failed to load ML model: {e} - using fallback")

    def get_velocity_score(self, features: Dict) -> float:
        # Rapid transaction detection logic
        # High frequency in 24h or high velocity score feature
        freq = float(features.get('frequency_24h', features.get('transaction_frequency_24h', 0)))
        velocity = float(features.get('velocity', features.get('velocity_score', 0)))
        
        # Heuristic: freq > 15 is high risk
        freq_norm = min(freq / 20.0, 1.0)
        # velocity is already normalized in transactions.py (tx per minute)
        # Let's say 1 tx per minute is high
        velocity_norm = min(velocity, 1.0)
        return (freq_norm * 0.5) + (velocity_norm * 0.5)

    def get_geo_anomaly_score(self, features: Dict) -> float:
        # Geo distance based scoring
        dist = float(features.get('location_distance', 0))
        geo_score = float(features.get('geo_location_score', 0))
        
        # Heuristic: > 800km is high risk
        dist_norm = min(dist / 1000.0, 1.0)
        return (dist_norm * 0.5) + (geo_score * 0.5)

    def get_behavioral_score(self, features: Dict) -> float:
        # Behavioral deviation scoring
        dev = float(features.get('device_changed', 0))
        beh = float(features.get('behavior_score', 0))
        
        # Heuristic: device change + behavioral deviation
        return (dev * 0.4) + (beh * 0.6)

    def score(self, features: Dict) -> Tuple[float, str]:
        """
        Implements PART 2 Hybrid Fraud Detection.
        Risk Score = 0.6 * Best Model Probability + 0.2 * Isolation Forest Score + 0.2 * Velocity Detection Score
        """
        # Validate Input (Part 1 Requirement)
        if not self.validate_input(features):
            print("Adversarial Input Warning: Anomalous feature ranges detected.")

        model_prob = 0.5
        scaled_data = None
        
        if ML_AVAILABLE and self.model and self.scaler:
            try:
                # Prepare data
                df = pd.DataFrame([features])
                # Ensure all columns present
                for col in self.feature_columns:
                    if col not in df.columns:
                        df[col] = 0
                df = df[self.feature_columns]
                
                scaled_data = self.scaler.transform(df)
                model_prob = self.model.predict_proba(scaled_data)[0][1]
            except Exception as e:
                print(f"ML Inference Error: {e}")
        else:
            # Fallback rule-based scoring
            amount = float(features.get('amount', 0))
            freq_24h = float(features.get('frequency_24h', features.get('transaction_frequency_24h', 0)))
            
            # Simple rule-based risk assessment
            if amount > 150000:
                model_prob = 0.9  # High amount = high risk
            elif amount > 10000:
                model_prob = 0.6  # Medium amount = medium risk
            else:
                model_prob = 0.2  # Low amount = low risk
                
            # Adjust for frequency
            if freq_24h > 10:
                model_prob = min(model_prob + 0.2, 1.0)

        # Isolation Forest Anomaly Score (normalized to 0-1)
        iso_score = 0.5
        if ML_AVAILABLE and self.iso_forest and scaled_data is not None:
            try:
                raw_iso_score = -self.iso_forest.score_samples(scaled_data)[0]  # Higher is more anomalous
                iso_score = min(max(raw_iso_score, 0), 1)
            except: pass

        velocity_score = self.get_velocity_score(features)
        
        graph_fraud = float(features.get('graph_fraud_score', 0.0))
        receiver_rep = float(features.get('receiver_reputation_risk', 0.0))
        scam_prob = float(features.get('scam_message_probability', 0.0))
        
        behavioral_score = max(iso_score, velocity_score)
        
        # Hybrid Formula
        hybrid_score = (0.35 * model_prob) + (0.25 * graph_fraud) + (0.20 * behavioral_score) + (0.10 * receiver_rep) + (0.10 * scam_prob)
        
        # Risk Levels Base Logic
        if hybrid_score < 0.3:
            level = "LOW"
        elif hybrid_score < 0.7:
            level = "MEDIUM"
        else:
            level = "HIGH"
            
        # ── Policy-Based Hard Overrides (USER REQUIREMENT) ──────────────────
        amt = float(features.get('amount', 0))
        user_age = int(features.get('user_age', 0))

        if user_age > 25:
            if amt <= 10000:
                level = "LOW"
                hybrid_score = min(hybrid_score, 0.29)
            elif amt < 100000:
                level = "MEDIUM"
                hybrid_score = min(max(hybrid_score, 0.35), 0.69)
            else:
                level = "HIGH"
                hybrid_score = max(hybrid_score, 0.85)
        else:
            if amt < 10000:
                level = "LOW"
                hybrid_score = min(hybrid_score, 0.29)
            elif amt >= 150000:
                level = "HIGH"
                hybrid_score = max(hybrid_score, 0.85)
            elif amt >= 10000 and level == "LOW":
                level = "MEDIUM"
                hybrid_score = max(hybrid_score, 0.35)
            
        return float(hybrid_score), level

    def validate_input(self, features: Dict) -> bool:
        """Adversarial input validation: check for extreme values outside normal distribution."""
        # Simple heuristic: amount > 1M or negative values
        try:
            amt = float(features.get('transaction_amount', 0))
            if amt > 1000000 or amt < 0:
                return False
            if float(features.get('failed_login_attempts', 0)) > 20:
                return False
        except: return False
        return True

    def check_drift(self, current_dataset_hash: str) -> bool:
        """Logic to check if model needs retraining based on dataset hash match."""
        try:
            META_PATH = BASE_DIR / 'models' / 'model_version.json'
            if META_PATH.exists():
                with open(META_PATH, 'r') as f:
                    meta = json.load(f)
                return meta.get('dataset_hash') != current_dataset_hash
        except: pass
        return False

    def classify_risk(self, features: Dict) -> Dict:
        score, level = self.score(features)
        return {
            "risk_score": round(score, 4),
            "risk_level": level,
            "geo_analysis": self.get_geo_anomaly_score(features),
            "velocity_analysis": self.get_velocity_score(features),
            "behavior_analysis": self.get_behavioral_score(features)
        }

    def recommend_approvals(self, level: str, is_anomaly: bool = False) -> int:
        base = 1
        if level == 'HIGH': base = 3
        elif level == 'MEDIUM': base = 2
        
        if is_anomaly: base = max(base, 2)
        return base

    def anomaly(self, features: Dict) -> Tuple[float, bool]:
        """Returns anomaly score and boolean flag."""
        if not self.iso_forest or not self.scaler:
            return 0.5, False
        try:
            df = pd.DataFrame([features])
            for col in self.feature_columns:
                if col not in df.columns: df[col] = 0
            df = df[self.feature_columns]
            scaled = self.scaler.transform(df)
            score = -self.iso_forest.score_samples(scaled)[0]
            return float(score), bool(score > 0.6)
        except Exception as e:
            print(f"Anomaly inference error: {e}")
            return 0.5, False

    def train(self, samples: List[Dict]):
        """Placeholder for online training or trigger for batch training."""
        # In this project, we primarily use scripts/train_ml.py for full training.
        # This endpoint can return the current model status.
        return {"status": "success", "message": "Feedback received. Model will be updated in the next batch run.", "best_model_info": "Random Forest"}

    def feature_importance(self) -> list:
        if not self.model or not self.feature_columns:
            return []
        try:
            if hasattr(self.model, 'feature_importances_'):
                importances = self.model.feature_importances_
                return list(zip(self.feature_columns, importances))
            # Fallback for Logistic Regression
            elif hasattr(self.model, 'coef_'):
                importances = np.abs(self.model.coef_[0])
                importances = importances / np.sum(importances)
                return list(zip(self.feature_columns, importances))
        except: pass
        return []

# Global risk scorer instance
risk_scorer = RiskScorer()
