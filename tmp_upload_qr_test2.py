import requests, os

BASE='http://127.0.0.1:8000'
login_url=f'{BASE}/api/auth/login'
login_payload={'email':'testuser_alpha@test.com','password':'Test@1234','role':'sender'}
login_res=requests.post(login_url,json=login_payload)
print('Login status',login_res.status_code)
if login_res.status_code==200:
    tok=login_res.json()['access_token']
    headers={'Authorization':f'Bearer {tok}'}
    # Resolve absolute path safely
    script_dir=os.path.dirname(os.path.abspath(__file__))
    qr_path=os.path.join(script_dir,'test_scam_qr.png')
    print('QR path',qr_path)
    with open(qr_path,'rb') as f:
        files={'file':f}
        res=requests.post(f'{BASE}/api/scam/upload-qr',headers=headers,files=files)
        print('QR upload status',res.status_code)
        try:
            print('Response JSON',res.json())
        except Exception:
            print('Response text',res.text)
else:
    print('Login failed',login_res.text)
