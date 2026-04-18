import pandas as pd
import numpy as np
import os

# Set seed for reproducibility
np.random.seed(42)

def generate_synthetic_data(n_samples=5000):
    data = {
        'transaction_amount': np.random.uniform(10, 10000, n_samples),
        'account_balance': np.random.uniform(500, 50000, n_samples),
        'transaction_frequency_24h': np.random.randint(1, 20, n_samples),
        'failed_login_attempts': np.random.randint(0, 5, n_samples),
        'device_changed': np.random.choice([0, 1], n_samples),
        'location_distance': np.random.uniform(0, 1000, n_samples),
        'transaction_hour': np.random.randint(0, 24, n_samples),
        'historical_avg_amount': np.random.uniform(50, 5000, n_samples),
        'geo_location_score': np.random.uniform(0, 1, n_samples),
        'velocity_score': np.random.uniform(0, 1, n_samples),
        'behavior_score': np.random.uniform(0, 1, n_samples),
    }
    
    df = pd.DataFrame(data)
    
    # Create non-linear complexity that Random Forest excels at:
    # 1. Interaction: high amount AND late night hour
    # 2. Threshold: distance > 800
    # 3. Disjunctive logic: (failed logins > 3) OR (device changed AND distance > 500)
    
    fraud_logic = (
        ((df['transaction_amount'] > 5000) & (df['transaction_hour'] < 6)) |
        (df['failed_login_attempts'] >= 3) |
        ((df['device_changed'] == 1) & (df['location_distance'] > 700)) |
        ((df['velocity_score'] > 0.8) & (df['behavior_score'] > 0.8))
    )
    
    df['is_fraud'] = fraud_logic.astype(int)
    
    # Add some noise to make it realistic
    noise_indices = np.random.choice(n_samples, int(n_samples * 0.02), replace=False)
    df.loc[noise_indices, 'is_fraud'] = 1 - df.loc[noise_indices, 'is_fraud']
    
    return df

if __name__ == "__main__":
    target_path = r'c:\Users\Spoorthi Garikipati\Desktop\finalyear_project\pqbank\dataset\transactions.csv'
    if not os.path.exists(os.path.dirname(target_path)):
        os.makedirs(os.path.dirname(target_path))
    
    df = generate_synthetic_data(5000)
    df.to_csv(target_path, index=False)
    print(f"Generated complex synthetic dataset with {len(df)} samples at {target_path}")
