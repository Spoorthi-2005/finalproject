# 🚀 PQBank Quick Start Commands

## 1. Start Backend Server
```bash
cd pqbank
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
**Local URL:** http://127.0.0.1:8000

---

## 2. Train ML Models
```bash
cd pqbank
python train_rf_optimized.py
```
**Output:** Models saved to `models/best_model.pkl`

---

## 3. Deploy Smart Contract to Ganache

### Option A: Web UI (Recommended)
1. Open: http://127.0.0.1:8000/deploy.html
2. Make sure Ganache is running on http://127.0.0.1:7545
3. Click **"⚡ Deploy Direct (no MetaMask)"**
4. Click **"💾 Save Address to Backend"**

### Option B: Command Line
```bash
cd pqbank
python -c "
import requests
response = requests.post('http://127.0.0.1:8000/api/blockchain/deploy', 
                        headers={'Authorization': 'Bearer YOUR_TOKEN'})
print(response.json())
"
```

---

## 4. Access All Services

| Service | URL | Description |
|---------|------|-------------|
| **Sender Dashboard** | http://127.0.0.1:8000/sender.html | Submit & analyze transactions |
| **Admin Dashboard** | http://127.0.0.1:8000/admin.html | Monitor fraud & signatures |
| **Teller Dashboard** | http://127.0.0.1:8000/teller.html | Sign pending transactions |
| **Manager Dashboard** | http://127.0.0.1:8000/manager.html | Approve medium/high risk |
| **Analysis Page** | http://127.0.0.1:8000/analysis.html | ML + reputation analysis |
| **Contract Deploy** | http://127.0.0.1:8000/deploy.html | Deploy AuditLedger |
| **API Health** | http://127.0.0.1:8000/api/health | Check backend status |

---

## 5. Test Analysis Workflow

1. **Submit Transaction** from Sender dashboard
2. **Click "Analyze Transaction Risk"** button
3. **Upload QR** (optional) or enter details manually
4. **Select ML Model** → Compute risk
5. **Compute all components** → Final risk
6. **Update Transaction** → Changes signature requirements

---

## 6. Common Issues & Solutions

### ML Model Not Loading
```bash
pip install scikit-learn joblib pandas numpy
```

### OpenCV QR Not Working
```bash
pip install opencv-python pyzbar pillow
```

### Ganache Connection Issues
- Check Ganache is running on port 7545
- Verify GANACHE_URL env var: `echo $GANACHE_URL`
- Restart backend after contract deployment

### Database Issues
```bash
cd pqbank
python -c "from app.database import run_light_migrations; run_light_migrations()"
```

---

## 7. Environment Setup (One-time)

```bash
# Install dependencies
pip install -r requirements.txt

# Set environment variables (optional)
export GANACHE_URL="http://127.0.0.1:7545"
export SENDER_ADDRESS="0x..."  # From Ganache
export SENDER_PRIV="your_private_key"
```

---

## 8. Development Ports

| Port | Service |
|-------|---------|
| 8000 | Backend API + Static Files |
| 7545 | Ganache RPC |
| 3000 | Alternative Frontend (if used) |

---

## 🎯 Quick Test Commands

```bash
# Test ML Risk Analysis
curl -X POST "http://127.0.0.1:8000/api/analysis/model-risk" \
     -H "Content-Type: application/json" \
     -H "Authorization: Bearer YOUR_TOKEN" \
     -d '{"tx_id": 1, "model": "random_forest"}'

# Test QR Decoding
curl -X POST "http://127.0.0.1:8000/api/qr/decode" \
     -F "file=@test_qr.png"

# Check Backend Health
curl "http://127.0.0.1:8000/api/health"
```

---

**🚀 Ready to go!** Start with step 1 and work your way through.
