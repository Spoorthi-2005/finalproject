#!/usr/bin/env python3
"""
Simple ML Training Script - No Parallel Processing
"""

import os
os.environ['PYTHONWARNINGS'] = 'ignore'

import warnings
warnings.filterwarnings('ignore')

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, roc_auc_score
from sklearn.preprocessing import RobustScaler
import joblib
from pathlib import Path
import sys

print("\n" + "="*60)
print("🚀 SIMPLE RANDOM FOREST TRAINING")
print("="*60)

# Generate synthetic data
def generate_data(n_samples=2000):
    """Generate simple fraud/non-fraud data"""
    np.random.seed(42)
    
    n_fraud = int(n_samples * 0.3)
    n_normal = n_samples - n_fraud
    
    # Normal transactions
    normal_data = {
        'amount': np.random.lognormal(8, 1.2, n_normal),
        'frequency_24h': np.random.poisson(2, n_normal),
        'velocity_score': np.random.uniform(0, 0.3, n_normal),
        'location_distance': np.random.uniform(10, 100, n_normal),
        'geo_location_score': np.random.uniform(0, 0.3, n_normal),
        'device_changed': np.random.choice([0, 1], n_normal, p=[0.9, 0.1]),
        'behavior_score': np.random.uniform(0.3, 0.8, n_normal),
        'transaction_frequency_24h': np.random.poisson(3, n_normal),
        'time_of_day': np.random.uniform(0, 24, n_normal),
        'day_of_week': np.random.randint(0, 7, n_normal),
        'account_age_days': np.random.uniform(30, 1000, n_normal),
        'previous_fraud_count': np.random.choice([0, 1, 2], n_normal, p=[0.95, 0.04, 0.01])
    }
    
    # Fraud transactions (different patterns)
    fraud_data = {
        'amount': np.random.lognormal(10, 1.5, n_fraud),
        'frequency_24h': np.random.poisson(8, n_fraud),
        'velocity_score': np.random.uniform(0.4, 1.0, n_fraud),
        'location_distance': np.random.uniform(100, 500, n_fraud),
        'geo_location_score': np.random.uniform(0.4, 1.0, n_fraud),
        'device_changed': np.random.choice([0, 1], n_fraud, p=[0.3, 0.7]),
        'behavior_score': np.random.uniform(0.1, 0.4, n_fraud),
        'transaction_frequency_24h': np.random.poisson(10, n_fraud),
        'time_of_day': np.random.uniform(1, 6, n_fraud),  # Odd hours
        'day_of_week': np.random.randint(0, 7, n_fraud),
        'account_age_days': np.random.uniform(1, 100, n_fraud),
        'previous_fraud_count': np.random.choice([0, 1, 2, 3], n_fraud, p=[0.3, 0.4, 0.2, 0.1])
    }
    
    # Combine data
    combined = {}
    for key in normal_data:
        combined[key] = np.concatenate([normal_data[key], fraud_data[key]])
    
    df = pd.DataFrame(combined)
    df['is_fraud'] = np.concatenate([np.zeros(n_normal), np.ones(n_fraud)]).astype(int)
    df = df.sample(frac=1, random_state=42).reset_index(drop=True)
    
    return df

if __name__ == "__main__":
    try:
        # Generate data
        print(f"\n📊 GENERATING SYNTHETIC DATA:")
        df = generate_data()
        print(f"   Dataset shape: {df.shape}")
        print(f"   Fraud cases: {df['is_fraud'].sum()} ({df['is_fraud'].mean()*100:.1f}%)")
        
        # Prepare features
        features = [col for col in df.columns if col != 'is_fraud']
        X = df[features]
        y = df['is_fraud']
        
        # Split data
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42, stratify=y
        )
        
        print(f"\n🔄 TRAIN/TEST SPLIT:")
        print(f"   Training set: {X_train.shape[0]:,} samples")
        print(f"   Test set: {X_test.shape[0]:,} samples")
        
        # Scale features
        print(f"\n⚙️ FEATURE SCALING:")
        scaler = RobustScaler()
        X_train_scaled = scaler.fit_transform(X_train)
        X_test_scaled = scaler.transform(X_test)
        print(f"   Features normalized ✓")
        
        # Train Random Forest (simple, no optimization)
        print(f"\n🌳 TRAINING RANDOM FOREST:")
        print(f"   Using simple parameters (no optimization)")
        
        rf = RandomForestClassifier(
            n_estimators=100,  # Reduced
            max_depth=10,      # Reduced
            min_samples_split=2,
            min_samples_leaf=1,
            random_state=42,
            n_jobs=1,          # No parallel processing
            class_weight='balanced'
        )
        
        print(f"   Training started...")
        rf.fit(X_train_scaled, y_train)
        print(f"   Training completed ✓")
        
        # Evaluate
        y_pred = rf.predict(X_test_scaled)
        y_proba = rf.predict_proba(X_test_scaled)[:, 1]
        
        accuracy = accuracy_score(y_test, y_pred)
        precision = precision_score(y_test, y_pred, zero_division=0)
        recall = recall_score(y_test, y_pred, zero_division=0)
        f1 = f1_score(y_test, y_pred, zero_division=0)
        auc = roc_auc_score(y_test, y_proba)
        
        print(f"\n🏆 MODEL PERFORMANCE:")
        print(f"   ✅ Accuracy:  {accuracy:.4f} ({accuracy*100:.2f}%)")
        print(f"   🎯 Precision: {precision:.4f}")
        print(f"   🔄 Recall:    {recall:.4f}")
        print(f"   📈 F1-Score:  {f1:.4f}")
        print(f"   📊 AUC-ROC:   {auc:.4f}")
        
        # Save model
        try:
            models_dir = Path('models')
            models_dir.mkdir(exist_ok=True)
            
            model_path = models_dir / 'best_model.pkl'
            payload = {
                'model': rf,
                'scaler': scaler,
                'features': features,
                'model_name': 'Random Forest (Simple)',
                'metrics': {
                    'accuracy': accuracy,
                    'precision': precision,
                    'recall': recall,
                    'f1': f1,
                    'auc': auc
                }
            }
            
            joblib.dump(payload, model_path)
            
            print(f"\n💾 MODEL SAVED:")
            print(f"   Path: {model_path}")
            print(f"   Size: {model_path.stat().st_size / (1024*1024):.2f} MB")
            
        except Exception as e:
            print(f"\n❌ ERROR SAVING MODEL: {e}")
        
        print(f"\n" + "="*60)
        print(f"✨ TRAINING COMPLETE!")
        print(f"="*60 + "\n")
        
        if accuracy >= 0.85:
            print(f"🎉 GOOD ACCURACY: {accuracy*100:.2f}%")
        else:
            print(f"📊 Accuracy: {accuracy*100:.2f}%")
            
    except KeyboardInterrupt:
        print(f"\n\n⏹️  Training interrupted by user")
        sys.exit(0)
    except Exception as e:
        print(f"\n\n❌ TRAINING ERROR: {e}")
        print(f"   Please check your Python environment and dependencies")
        sys.exit(1)
