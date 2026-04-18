"""
Train the scam message detection model.
Uses TF-IDF vectorizer + Logistic Regression.
Saves to models/scam_model.pkl
"""
import pandas as pd
import joblib
from pathlib import Path
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.model_selection import cross_val_score
import numpy as np

BASE_DIR = Path(__file__).resolve().parent
DATASET_PATH = BASE_DIR / "dataset" / "scam_messages.csv"
MODEL_PATH = BASE_DIR / "models" / "scam_model.pkl"

def train():
    print("=" * 60)
    print("🛡️  SCAM MESSAGE DETECTION MODEL TRAINER")
    print("=" * 60)
    
    # Load dataset
    df = pd.read_csv(DATASET_PATH)
    print(f"\n📊 Dataset loaded: {len(df)} samples")
    print(f"   Scam messages: {df['label'].sum()}")
    print(f"   Normal messages: {len(df) - df['label'].sum()}")
    
    X = df['message'].values
    y = df['label'].values
    
    # Build pipeline: TF-IDF + Logistic Regression
    pipeline = Pipeline([
        ('tfidf', TfidfVectorizer(
            max_features=5000,
            ngram_range=(1, 2),  # unigrams + bigrams
            stop_words='english',
            lowercase=True,
            sublinear_tf=True,
        )),
        ('clf', LogisticRegression(
            C=1.0,
            max_iter=1000,
            class_weight='balanced',
            solver='lbfgs',
        )),
    ])
    
    # Cross-validation
    print("\n🔬 Running 3-fold cross-validation...")
    scores = cross_val_score(pipeline, X, y, cv=3, scoring='accuracy')
    print(f"   CV Accuracy: {scores.mean():.4f} (+/- {scores.std():.4f})")
    
    # Train on full dataset
    print("\n🏗️  Training on full dataset...")
    pipeline.fit(X, y)
    
    # Test predictions
    test_msgs = [
        "Send ₹500 to unlock your account",
        "Pay rent to landlord",
        "Complete merchant task earn salary daily",
        "Grocery shopping at supermarket",
        "Registration fee required to start job earn 50000",
    ]
    print("\n🧪 Test Predictions:")
    for msg in test_msgs:
        prob = pipeline.predict_proba([msg])[0][1]
        label = "⚠️ SCAM" if prob > 0.5 else "✅ SAFE"
        print(f"   {label} ({prob:.3f}): {msg}")
    
    # Save model
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipeline, MODEL_PATH)
    print(f"\n💾 Model saved to: {MODEL_PATH}")
    print(f"   Model size: {MODEL_PATH.stat().st_size / 1024:.1f} KB")
    print("\n" + "=" * 60)
    print("✅ TRAINING COMPLETE")
    print("=" * 60)

if __name__ == "__main__":
    train()
