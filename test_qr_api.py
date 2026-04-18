import requests

login_res = requests.post('http://127.0.0.1:8000/api/auth/login', json={'email': 'testuser_alpha@test.com', 'password': 'Test@1234', 'role': 'sender'})
print("Login status:", login_res.status_code)

if login_res.status_code == 200:
    tok = login_res.json()['access_token']
    with open('test_scam_qr.png', 'rb') as f:
        qr_res = requests.post('http://127.0.0.1:8000/api/scam/upload-qr', headers={'Authorization': f'Bearer {tok}'}, files={'file': f})
    print("QR response:", qr_res.status_code)
    try:
        print(qr_res.json())
    except:
        print(qr_res.text)
else:
    print(login_res.text)
