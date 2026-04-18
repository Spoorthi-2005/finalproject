import urllib.request
import json

# Test the signature generation endpoint
try:
    # Generate a signature first
    message = "tx_id=1|amount=1000|from=ACC001|to=ACC002|desc=test|signer=9|sig_ts=2026-01-20T10:14:12.075Z"
    payload = json.dumps({"message": message}).encode()
    req = urllib.request.Request('http://127.0.0.1:8000/api/keys/sign-public', data=payload, headers={'Content-Type': 'application/json'})
    
    with urllib.request.urlopen(req) as response:
        result = json.loads(response.read().decode())
        print(f'✅ Signature generation working: {result["signature"][:50]}...')
        print(f'Role: {result["role"]}')
        print(f'Transaction Hash: {result["transaction_hash"]}')
        
except Exception as e:
    print(f'❌ Signature generation error: {e}')

print('\n' + '='*50 + '\n')

# Test the health endpoint
try:
    with urllib.request.urlopen('http://127.0.0.1:8000/api/health') as response:
        result = json.loads(response.read().decode())
        print(f'✅ Health endpoint: {result}')
        
except Exception as e:
    print(f'❌ Health endpoint error: {e}')

print('\n' + '='*50 + '\n')

# Test the keys test endpoint
try:
    with urllib.request.urlopen('http://127.0.0.1:8000/api/keys/test') as response:
        result = json.loads(response.read().decode())
        print(f'✅ Keys test endpoint: {result}')
        
except Exception as e:
    print(f'❌ Keys test endpoint error: {e}')
