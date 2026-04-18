import requests
import json
import time

BASE_URL = "http://127.0.0.1:8000/api"
EMAIL = "test_sender@example.com"
PASSWORD = "Password@123" # Standard strong password from common patterns

def test_otp_flow():
    # 1. Login
    try:
        r = requests.post(f"{BASE_URL}/auth/login", json={"email": EMAIL, "password": PASSWORD})
        if r.status_code != 200:
             print(f"Login failed: {r.text}")
             return
        token = r.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        print("SUCCESS: Login Successful")
    except Exception as e:
        print(f"Login error: {e}")
        return

    # 2. Generate OTP
    tx_data = {"amount": 500, "to_account": "PQ-ACC-RECEIVER"}
    try:
        r = requests.post(f"{BASE_URL}/otp/generate", json=tx_data, headers=headers)
        print(f"OTP Generate: {r.status_code} - {r.text}")
    except Exception as e:
        print(f"OTP Generate error: {e}")

    # 3. Verify OTP (Forced failure first)
    try:
        r = requests.post(f"{BASE_URL}/otp/verify", json={"otp": "000000", **tx_data}, headers=headers)
        print(f"EXPECTED FAIL: OTP Verify: {r.status_code} - {r.json()['detail']}")
    except Exception as e:
        print(f"OTP Verify error: {e}")

    print("\n--- TEST COMPLETE ---")
    print("Check terminal logs for the actual 6-digit code if SMTP is not configured.")

if __name__ == "__main__":
    test_otp_flow()
