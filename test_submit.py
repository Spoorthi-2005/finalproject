import urllib.request
import json

# Test creating a simple transaction first
try:
    # Create transaction data
    tx_data = {
        'from_account': 'ACC001',
        'to_account': 'ACC002', 
        'amount': 1000,
        'description': 'Test transaction'
    }
    
    payload = json.dumps(tx_data).encode()
    req = urllib.request.Request('http://127.0.0.1:8000/api/transactions/', data=payload, headers={'Content-Type': 'application/json'})
    
    with urllib.request.urlopen(req) as response:
        result = json.loads(response.read().decode())
        print(f'Created transaction ID: {result["id"]}')
        
except Exception as e:
    print(f'Error creating transaction: {e}')
