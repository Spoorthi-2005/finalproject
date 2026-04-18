import json, urllib.request, urllib.error
req = urllib.request.Request(
    'http://127.0.0.1:8000/api/ml/predict',
    data=json.dumps({"amount":6700000,"frequency":5,"sender_age":12,"receiver_age":5,"cross_bank":1,"time_of_day":14,"hist_reject_rate":0.1}).encode('utf-8'),
    headers={'Content-Type': 'application/json'}
)
try:
    print(urllib.request.urlopen(req).read().decode())
except urllib.error.HTTPError as e:
    print(e.code, e.read().decode())
