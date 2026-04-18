import pandas as pd
import os
from pathlib import Path

# Create dataset folder if it does not exist
dataset_dir = Path("dataset")
dataset_dir.mkdir(parents=True, exist_ok=True)

csv_path = dataset_dir / "scam_messages.csv"

# Example data
data = [
    {"message": "Recharge ₹250 get ₹981", "label": 1},
    {"message": "Complete merchant task to earn salary", "label": 1},
    {"message": "Registration fee required to start job", "label": 1},
    {"message": "Click this link to claim your lottery prize", "label": 1},
    {"message": "Send money to this UPI to unlock your account immediately", "label": 1},
    {"message": "Pay electricity bill today", "label": 0},
    {"message": "Send rent payment", "label": 0},
    {"message": "Monthly salary credited", "label": 0},
    {"message": "Grocery shopping", "label": 0},
    {"message": "Dinner with friends", "label": 0},
]

df = pd.DataFrame(data)
df.to_csv(csv_path, index=False)
print(f"Created {csv_path}")
