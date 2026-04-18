import json, urllib.request, urllib.error
req = urllib.request.Request(
    'http://127.0.0.1:8000/api/ml/predict',
    data=json.dumps({"amount":30000,"frequency":5,"sender_age":12,"receiver_age":5,"cross_bank":1,"time_of_day":14,"hist_reject_rate":0.1}).encode('utf-8'),
    headers={'Content-Type': 'application/json'}
)
try:
    print("SUCCESS")
    print(urllib.request.urlopen(req).read().decode())
except urllib.error.HTTPError as e:
    print("HTTP ERROR", e.code)
    print(e.read().decode())
except Exception as e:
    print("ERROR", str(e))
