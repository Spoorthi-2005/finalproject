import requests, json, os

login_url='http://127.0.0.1:8000/api/auth/login'
login_payload={'email':'testuser_alpha@test.com','password':'Test@1234','role':'sender'}
login_res=requests.post(login_url,json=login_payload)
print('Login status',login_res.status_code)
if login_res.status_code==200:
    tok=login_res.json()['access_token']
    headers={'Authorization':f'Bearer {tok}'}
    qr_path=os.path.join(os.path.dirname(__file__),'test_scam_qr.png')
    with open(qr_path,'rb') as f:
        files={'file':f}
        res=requests.post('http://127.0.0.1:8000/api/scam/upload-qr',headers=headers,files=files)
        print('QR upload status',res.status_code)
        try:
            print(res.json())
        except Exception as e:
            print('Response text',res.text)
else:
    print('Login failed',login_res.text)
