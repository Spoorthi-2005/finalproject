from app.services.ml_risk import risk_scorer
features = {"amount":300000,"frequency":5,"sender_age":12,"receiver_age":5,"cross_bank":1,"time_of_day":14,"hist_reject_rate":0.1}
print("Anomaly:", risk_scorer.anomaly(features))
print("Score:", risk_scorer.score(features))
print("Approvals:", risk_scorer.recommend_approvals("HIGH", True))
print("SUCCESS")
