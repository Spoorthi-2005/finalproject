import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
import joblib
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_PATH = BASE_DIR / "dataset" / "scam_messages.csv"
MODEL_PATH = BASE_DIR / "models" / "scam_model.pkl"

if not DATA_PATH.exists():
    print(f"Data file not found at {DATA_PATH}")
    exit(1)

df = pd.read_csv(DATA_PATH)

# Train a simple pipeline
pipeline = make_pipeline(TfidfVectorizer(), LogisticRegression())
pipeline.fit(df["message"], df["label"])

MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
joblib.dump(pipeline, MODEL_PATH)

print(f"Model trained and saved to {MODEL_PATH}")

def detect_scam(message: str) -> float:
    prob = pipeline.predict_proba([message])[0][1]
    return prob

print(f"Sample detection 'Recharge now for cashback': {detect_scam('Recharge now for cashback')}")
