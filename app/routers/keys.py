from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from ..services.crypto_service import signature_service
from ..routers.auth import get_current_user
from .. import models

router = APIRouter(prefix="/keys", tags=["keys"]) 

class SignRequest(BaseModel):
    message: str


@router.get("/ed25519/generate")
def generate_ed25519_keypair():
    """Generate Ed25519 keypair for testing purposes"""
    try:
        # Get public keys for all roles
        teller_pub = signature_service.get_public_key("teller")
        manager_pub = signature_service.get_public_key("manager")
        admin_pub = signature_service.get_public_key("admin")
        
        return {
            "teller": {"public_key": teller_pub},
            "manager": {"public_key": manager_pub},
            "admin": {"public_key": admin_pub},
            "note": "Ed25519 keys are generated and stored securely on server. In production, consider client-side key generation."
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Key generation failed: {str(e)}")


@router.get("/test")
def test_endpoint():
    """Test endpoint to verify routing works"""
    return {"status": "keys router working", "ed25519": "available"}


@router.post("/sign")
def generate_signature(
    request: SignRequest,
    current_user: models.User = Depends(get_current_user)
):
    """Generate Ed25519 signature for a message using the user's role key"""
    try:
        # Create transaction data from message
        # Parse message format: tx_id=12|amount=1000|from=acct1|to=acct2|desc=payment|signer=9|sig_ts=2026-01-20T10:14:12.075Z
        parts = request.message.split('|')
        tx_data = {}
        for part in parts:
            if '=' in part:
                key, value = part.split('=', 1)
                tx_data[key] = value
        
        # Sign with the user's role
        signature_data = signature_service.sign_transaction(current_user.role, tx_data)
        
        return {
            "signature": signature_data["signature"],
            "role": current_user.role,
            "transaction_hash": signature_data["signature_payload"]["feature_hash"],
            "public_key": signature_data["public_key"]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Signature generation failed: {str(e)}")


@router.post("/sign-public")
def generate_signature_public(request: SignRequest):
    """Generate Ed25519 signature for testing (no auth required)"""
    try:
        # Create transaction data from message
        # Parse message format: tx_id=12|amount=1000|from=acct1|to=acct2|desc=payment|signer=9|sig_ts=2026-01-20T10:14:12.075Z
        parts = request.message.split('|')
        tx_data = {}
        for part in parts:
            if '=' in part:
                key, value = part.split('=', 1)
                tx_data[key] = value
        
        # Default to teller role for public testing
        signature_data = signature_service.sign_transaction("teller", tx_data)
        
        return {
            "signature": signature_data["signature"],
            "role": "teller",
            "transaction_hash": signature_data["signature_payload"]["feature_hash"],
            "public_key": signature_data["public_key"]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Signature generation failed: {str(e)}")



@router.get("/public/{role}")
def get_public_key(role: str):
    """Get public key for a specific role"""
    try:
        if role not in ["teller", "manager", "admin"]:
            raise HTTPException(status_code=400, detail=f"Invalid role: {role}")
        
        public_key = signature_service.get_public_key(role)
        return {"role": role, "public_key": public_key}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get public key: {str(e)}")


@router.get("/required-signatures/{risk_level}")
def get_required_signatures(risk_level: str):
    """Get required signature roles for a risk level"""
    try:
        required_roles = signature_service.get_required_signatures(risk_level)
        return {"risk_level": risk_level.upper(), "required_roles": required_roles}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid risk level: {str(e)}")
