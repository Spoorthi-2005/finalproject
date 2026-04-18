import joblib
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
SCAM_MODEL_PATH = BASE_DIR / "models" / "scam_model.pkl"

if not SCAM_MODEL_PATH.exists():
    print("Model not found")
else:
    model = joblib.load(SCAM_MODEL_PATH)
    msg = "Earn daily income by completing Telegram assignments pay registration fee"
    prob = model.predict_proba([msg])[0][1]
    print(f"Prob for '{msg}': {prob}")
