# PQBank Security System — Algorithms, Formulas, and End-to-End Data Flow

This document explains **every major algorithm** used in the PQBank AI‑Driven Secure Digital Banking System, including:

- **What the algorithm does**
- **Inputs / outputs**
- **Exact formula(s)** and thresholds used
- **Where it is implemented** (files / functions)
- **How modules interlink** in the transaction pipeline

---

## 0) System pipeline (how modules interlink)

### 0.1 High-level flow

1. **User Authentication** (JWT)
2. **Transaction submission** (Sender)
3. **OTP verification** (email OTP)
4. **Security layers compute risk signals**
   - QR decode → receiver extraction (optional UI step)
   - Receiver reputation risk
   - Scam message detection probability (NLP)
   - Behavioral anomaly signals (velocity / Isolation Forest)
   - Graph fraud score (collector + PageRank)
   - ML fraud probability (Random Forest)
5. **Risk score calculation** (weighted hybrid formula)
6. **Policy overrides** (amount-based hard rules)
7. **Parent protection** (age ≤ 25 and HIGH risk → guardian approval hold)
8. **Multi-signature authorization** (Teller / Manager / Admin)
9. **Blockchain anchoring** (Ethereum smart contract)
10. **Ledger + audit logs + alerts**

### 0.2 Primary modules and where they run

- **Backend (FastAPI)** computes risk signals and enforces blocking/approval rules.
- **Frontend (HTML/JS dashboards)** collects inputs (tx fields, QR upload) and triggers APIs; MetaMask anchors approved transactions.
- **Database (SQLite via SQLAlchemy)** stores users/transactions/signatures/alerts/receivers.
- **Smart Contract (Solidity)** stores immutable audit logs + enforces replay protection (nonce + timestamp).

---

## 1) Authentication & Authorization

### 1.1 Password hashing (bcrypt)

- **Goal**: Store passwords securely (never plaintext)
- **Algorithm**: bcrypt SHA‑256 wrapper (`bcrypt_sha256`) via Passlib
- **Inputs**: plaintext password
- **Output**: salted bcrypt hash
- **Implementation**:
  - `app/routers/auth.py`
    - `hash_password(password: str) -> str`
    - `verify_password(password: str, password_hash: str) -> bool`

**Important logic**:
- Password is truncated to 72 bytes before bcrypt verification (bcrypt limitation).

---

### 1.2 JWT session tokens

- **Goal**: Stateless authentication + role-based authorization
- **Algorithm**: JWT signed token (HMAC using project secret)
- **Inputs**: user id, role, expiry
- **Output**: `access_token`
- **Implementation**:
  - `app/routers/auth.py`
    - `create_access_token(user)`: creates signed JWT
    - `get_current_user(...)`: validates JWT and loads user from DB
    - `require_role(...)`: enforces RBAC

**Token payload fields**:
- `sub` = user id
- `role` = user role
- `name` = full name
- `exp` = expiry
- `jti` = unique token id

---

## 2) OTP Transaction Verification

- **Goal**: Prevent unauthorized payment initiation
- **Algorithm**: Time-limited 6-digit OTP (random)
- **Inputs**:
  - Amount
  - Receiver account
  - OTP code entered by user
- **Outputs**:
  - OTP verification success/failure

**Implementation**:
- `app/routers/otp.py`
  - `POST /api/otp/generate`
  - `POST /api/otp/verify`

**OTP generation**:
- OTP is 6 digits produced via secure randomness (`secrets.randbelow(10)` in a loop)

**OTP constraints / security checks**:
- OTP expires after configured TTL (default ~60 seconds)
- OTP attempts limited (`otp_max_attempts`)
- OTP session is bound to **amount + to_account**
  - Prevents OTP reuse for a different transaction

---

## 3) QR Scam Detection Module

- **Goal**: Decode QR payment requests and extract receiver identity before sending money.
- **Algorithms / libraries**:
  - OpenCV image decode: `cv2.imdecode`
  - QR decode: `pyzbar.pyzbar.decode`
  - URL parsing: `urllib.parse`

**Inputs**:
- QR image bytes (uploaded)

**Outputs**:
- `decoded_data` (raw QR payload string)
- `receiver_account` (UPI ID or extracted receiver)
- `amount` (if present in QR payload)

**Implementation**:
- Backend decoding logic:
  - `app/services/scam.py` → `decode_qr(image_bytes)`
- API endpoint:
  - `app/routers/scam_detection.py` → `POST /api/scam/upload-qr`
- Sender UI calls this endpoint:
  - `app/static/sender.html` QR upload widget

**UPI parsing example**:
- QR payload:
  - `upi://pay?pa=scammer@upi&pn=Merchant&am=250`
- Extracted params:
  - `pa` → receiver
  - `am` → amount

---

## 4) Scam Message Detection (Telegram/Phishing Scam NLP)

- **Goal**: Detect scam-like payment requests from messages such as Telegram job scams, merchant task scams, phishing payment requests.
- **Algorithm**:
  - TF‑IDF vectorizer
  - Logistic Regression classifier
  - combined into a scikit-learn pipeline

### 4.1 Training

**Inputs**:
- Dataset CSV: `dataset/scam_messages.csv`
  - Columns: `message`, `label`
  - `label=1` scam, `label=0` normal

**Implementation**:
- Script: `scripts/train_scam_model.py`
- Output model: `models/scam_model.pkl`

### 4.2 Inference

**Function**:
- `app/services/scam.py` → `detect_scam(message: str) -> float`

**Input**: message string
**Output**: scam probability `p ∈ [0,1]`

### 4.3 Blocking rule (server-side enforcement)

**Rule**:
- If `scam_prob > 0.7` then transaction is **blocked**.

**Implementation**:
- `app/routers/transactions.py` → inside `create_transaction(...)`
  - Creates a transaction with:
    - `status = "rejected"`
    - `risk_level = "HIGH"`
    - `risk_score = 1.0`
  - Creates an **Alert** row (`alerts` table) with `status="blocked"`
  - Adds an audit log entry `action="rejected"`
  - Returns the blocked transaction as normal API output (prevents frontend JSON errors)

---

## 5) Receiver Reputation System

- **Goal**: Maintain a reputation score for each receiver and convert it into risk.

### 5.1 Data model

- Table: `receivers`
- ORM model: `app/models.py` → `class Receiver`

Columns:
- `receiver_id` (unique)
- `total_transactions`
- `fraud_reports`
- `account_age_days`
- `reputation_score`

### 5.2 Reputation score formula

**Formula (as implemented)**:

`reputation_score = 0.5 × total_transactions − 0.3 × fraud_reports + 0.2 × account_age_days`

### 5.3 Convert reputation score → risk

We convert low reputation to higher risk:

`risk = clamp((10 - reputation_score) / 10, 0..1)`

- If receiver is unknown: risk defaults high (`≈ 0.8`).

### 5.4 Automatic updates from transaction history

**When a transaction becomes approved**:
- Increment receiver `total_transactions`

**When a transaction is rejected/blocked**:
- Increment receiver `fraud_reports`

**Implementation**:
- `app/services/scam.py`
  - `upsert_receiver_on_success(db, receiver_account)`
  - `upsert_receiver_on_fraud_report(db, receiver_account)`

Wired into:
- `app/routers/transactions.py`
  - On approval: calls `upsert_receiver_on_success`
  - On rejection: calls `upsert_receiver_on_fraud_report`
  - On scam-block at creation: calls `upsert_receiver_on_fraud_report`

---

## 6) Behavioral Anomaly Detection

Behavioral risk is derived from:

1. **Transaction velocity / frequency** (computed live from DB)
2. **Isolation Forest anomaly** score (if present in ML payload)

### 6.1 Velocity / frequency features

Computed at transaction creation:
- `recent_10` = count of tx by same sender in last 10 minutes
- `recent_24` = count of tx by same sender in last 24 hours

Derived features:
- `velocity = recent_10 / 10.0` (tx per minute)
- `frequency_24h = recent_24`

**Implementation**:
- `app/routers/transactions.py` in `create_transaction(...)`

### 6.2 Isolation Forest anomaly score

- If `iso_forest` is available in `models/best_model.pkl` payload:
  - `raw = -iso_forest.score_samples(scaled_data)[0]`
  - normalized to `0..1`

**Implementation**:
- `app/services/ml_risk.py` → `RiskScorer.score()`

### 6.3 BehavioralScore used in final risk

**Implementation logic**:

`behavioral_score = max(iso_score, velocity_score)`

Where:
- `velocity_score` is produced by `get_velocity_score(...)` in `ml_risk.py`

---

## 7) Graph Fraud Detection (PageRank + Multi-victim Collector)

- **Goal**: Detect scam networks and money collectors receiving funds from multiple victims.

### 7.1 Graph model

- Nodes = accounts (`from_account`, `to_account`)
- Directed edges = transactions `from → to`

Graph built from recent transactions (up to 500).

### 7.2 PageRank

PageRank is a centrality score. Implementation uses NetworkX:

`pr = nx.pagerank(G, alpha=0.85)`

Then normalized:

`pr_norm(node) = pr(node) / max(pr(all_nodes))`

### 7.3 Multi-victim collector heuristic

A receiver is suspicious if many unique senders pay them.

`collector_score = min(unique_senders_to_receiver / 5.0, 1.0)`

### 7.4 Final GraphFraudScore used in risk

**As implemented**:

`graph_score = 0.6 * collector_score + 0.4 * pr_norm(receiver)`

**Implementation**:
- `app/services/scam.py` → `calculate_graph_fraud_score(db, receiver_account)`

### 7.5 Graph API for visualization

API:
- `GET /api/scam/graph`

Returns:
- `nodes`: each includes
  - `id`, `pagerank` (normalized), `distinct_senders`, `in_degree`, `color`
- `links`: edges `{source, target, weight}`

**Implementation**:
- `app/routers/scam_detection.py` → `get_graph()`

---

## 8) Core ML Fraud Detection (Random Forest)

- **Goal**: Predict fraud probability based on features.
- **Algorithm**: `RandomForestClassifier`

**Inputs**:
- feature dict built in `create_transaction(...)` and normalized via scaler

**Output**:
- `FraudModelProbability = model.predict_proba(X)[0][1]`

**Implementation**:
- `app/services/ml_risk.py` → `RiskScorer.score()`
- Model loaded from `models/best_model.pkl`

Fallback (if model missing): amount + frequency rules.

---

## 9) Final Risk Score (Unified Hybrid Formula)

This is the **main formula** that combines modules.

**Inputs**:
- `model_prob` (Random Forest)
- `graph_fraud` (GraphFraudScore)
- `behavioral_score` (max of isolation forest + velocity)
- `receiver_rep` (Receiver reputation risk)
- `scam_prob` (NLP scam probability)

**Final formula (implemented)**:

`RiskScore = 0.35*model_prob + 0.25*graph_fraud + 0.20*behavioral_score + 0.10*receiver_rep + 0.10*scam_prob`

**Risk classification**:
- `< 0.3` → LOW
- `< 0.7` → MEDIUM
- `>= 0.7` → HIGH

**Implementation**:
- `app/services/ml_risk.py` → `RiskScorer.score()`

### 9.1 Amount-based policy overrides

After computing the hybrid score, the system enforces hard rules:

- Amount `< 10,000` → force LOW (score capped below 0.30)
- Amount `>= 150,000` → force HIGH (score raised to ≥ 0.85)
- Amount `>= 10,000` but predicted LOW → upgrade to MEDIUM

Implemented in:
- `app/services/ml_risk.py` → policy override section

---

## 10) Parent Protection Layer

- **Goal**: For younger users, pause HIGH-risk transactions until guardian approves.

**Rule implemented**:
- If `risk_level == "HIGH"` and `current_user.age <= 25`:
  - transaction status becomes `parent_approval_pending`
  - create alert with explanation

**Implementation**:
- Trigger: `app/routers/transactions.py` → `create_transaction(...)`
- Guardian approval endpoints:
  - `app/routers/parent.py`
    - `POST /api/parent/transaction/{tx_id}/approve?approve=true|false`
    - `GET /api/parent/alerts`
    - `GET /api/parent/transactions`
- UI:
  - `app/static/parent.html`

---

## 11) Multi-Signature Authorization

- **Goal**: Enforce risk-based governance approvals.

**Roles**:
- Teller, Manager, Admin

**Logic**:
- required signers depend on `risk_level`
- signing order checks (manager after teller; admin after teller+manager)

**Implementation**:
- `app/routers/transactions.py` → `sign_transaction(...)`
- Signature service: `app/services/crypto_service.py` (signature hashing, required roles)

---

## 12) Cryptographic Hashing + Audit Chain

- **Goal**: Integrity + non-repudiation across logs and blockchain payload
- **Algorithm**: SHA‑256 hashing

**Where used**:
- Transaction payload hashing
- Audit chain link hashes (`prev_hash`, `curr_hash`)
- Anchoring payload hash stored on-chain

**Implementation**:
- `signature_service.hash_transaction(...)`
- Audit append function: `app/services/audit.py` + `append_log(...)`

---

## 13) Blockchain Anchoring + Replay Attack Prevention

### 13.1 Smart contract storage

- **Contract**: `contracts/AuditLedger.sol`
- Function: `appendLog(...)`

Stores:
- tx id, action, actor id
- payload hash chain: prev/curr hashes
- timestamps

### 13.2 Replay attack prevention (nonce + timestamp)

**State**:
- `mapping(address => uint256) lastNonce`

**Rules**:
- `require(_nonce > lastNonce[msg.sender])`
- `require(_clientTimestamp <= block.timestamp)`
- `require(block.timestamp - _clientTimestamp <= MAX_TIME_SKEW)`

### 13.3 Frontend MetaMask execution

- JS dashboards call `appendLog(...)` via ethers.js.
- The code includes `gasLimit` and shows detailed errors.

Implementation:
- `app/static/admin.html`, `manager.html`, `teller.html`, `sender.html`, `auditor.html`

---

## 14) Inputs summary (what each module consumes)

### Transaction creation input (`POST /api/transactions/`)
- amount
- from_account
- to_account
- description
- timestamp (client)

### Derived signals computed automatically
- velocity, frequency_24h
- scam_prob (NLP)
- receiver reputation risk
- graph fraud score
- random forest probability
- behavioral score

### Outputs
- risk_score, risk_level
- required_signatures
- status: pending / parent_approval_pending / approved / rejected

---

## 15) How to demonstrate (example)

1. In Sender dashboard, paste description:
   - “Complete merchant task to earn salary”
2. Create transaction.
3. Backend scam model returns `scam_prob > 0.7`.
4. Transaction is automatically:
   - rejected
   - alert created
   - receiver fraud report incremented
5. Fraud network graph begins showing red suspicious nodes once multiple senders pay same receiver.

---

## Appendix A — Code pointers (quick reference)

- Authentication/JWT: `app/routers/auth.py`
- OTP: `app/routers/otp.py`
- Transactions pipeline: `app/routers/transactions.py`
- Risk scoring: `app/services/ml_risk.py`
- Scam/QR/graph/reputation: `app/services/scam.py`
- Scam API endpoints: `app/routers/scam_detection.py`
- Parent workflow: `app/routers/parent.py`
- Smart contract: `contracts/AuditLedger.sol`

