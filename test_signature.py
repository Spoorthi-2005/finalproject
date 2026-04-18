import requests
import json

# Test the signature endpoint
url = "http://127.0.0.1:8000/api/keys/sign-public"
payload = {
    "message": "tx_id=1|amount=1000|from=acct1|to=acct2|desc=test|signer=9|sig_ts=2026-01-20T10:14:12.075Z"
}

try:
    response = requests.post(url, json=payload)
    print(f"Status Code: {response.status_code}")
    print(f"Response: {response.text}")
    
    if response.status_code == 200:
        data = response.json()
        print(f"Generated Signature: {data['signature'][:50]}...")
        print("✅ Ed25519 signature generation working!")
    else:
        print(f"❌ Error: {response.text}")
        
except Exception as e:
    print(f"❌ Exception: {e}")
