\# PQBank Security System

A secure digital banking transaction system with role-based access control,
multi-signature approvals, ML-based risk analysis, and immutable audit trails.

## Features

- Role-based authentication (Admin, Sender, Teller, Manager, Auditor, Regulator)
- Secure transaction lifecycle with risk-aware approval policies
- Multi-signature approval workflow using Ed25519 digital signatures
- SHA-256 transaction hashing for integrity
- Machine learning risk scoring using Random Forest
- Blockchain-style validation and immutable audit logging
- Real-time transaction monitoring and compliance

## Tech Stack

- Backend: FastAPI, SQLAlchemy
- Frontend: HTML, CSS, JavaScript
- Database: SQLite
- Cryptography: Ed25519, SHA-256
- ML: Scikit-learn (Random Forest)
- Blockchain: Private Ethereum (Ganache)

## System Flow

1. **Sender** initiates transaction
2. **ML Risk Analysis** evaluates risk (LOW/MEDIUM/HIGH)
3. **Required Signatures** based on risk level:
   - LOW: Teller signature
   - MEDIUM: Teller + Manager signatures
   - HIGH: Teller + Manager + Admin signatures
4. **Blockchain Validation** verifies all signatures and policies
5. **Approval/Rejection** based on validation results
6. **Immutable Ledger Storage** of approved transactions

## How to Run

```bash
pip install -r requirements.txt
python seed_admin.py
uvicorn app.main:app --reload
```

## Security Guarantees

- **Integrity**: SHA-256 hashing ensures data integrity
- **Authentication**: Ed25519 digital signatures verify identity
- **Authorization**: Role-based multi-signature enforcement
- **Non-repudiation**: Cryptographic signatures provide proof of action
- **Auditability**: Immutable blockchain ledger for compliance
- **Fraud Prevention**: ML risk analysis identifies suspicious transactions
