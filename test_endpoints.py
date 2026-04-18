import urllib.request
import json

# Test the health endpoint
try:
    with urllib.request.urlopen("http://127.0.0.1:8000/api/health") as response:
        data = response.read().decode()
        print(f"Health endpoint: {data}")
except Exception as e:
    print(f"Health endpoint error: {e}")

# Test the keys test endpoint  
try:
    with urllib.request.urlopen("http://127.0.0.1:8000/api/keys/test") as response:
        data = response.read().decode()
        print(f"Keys test endpoint: {data}")
except Exception as e:
    print(f"Keys test endpoint error: {e}")

# Test the signature endpoint
try:
    url = "http://127.0.0.1:8000/api/keys/sign-public"
    payload = json.dumps({"message": "test"}).encode()
    req = urllib.request.Request(url, data=payload, headers={'Content-Type': 'application/json'})
    
    with urllib.request.urlopen(req) as response:
        data = response.read().decode()
        print(f"Signature endpoint: {data}")
except Exception as e:
    print(f"Signature endpoint error: {e}")
