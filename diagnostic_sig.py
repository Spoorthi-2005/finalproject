from app.services.crypto_service import signature_service
import hashlib
import json
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import hashes, serialization

tx_data = {"id": 1, "amt": 100}
sig_data = signature_service.sign_transaction("teller", tx_data)
payload = sig_data["signature_payload"]
message = json.dumps(payload, sort_keys=True)
print(f"Message: {message}")

sig_hex = sig_data["signature"]
pub_pem = sig_data["public_key"]

print(f"Sig Hex: {sig_hex[:20]}...")
print(f"Pub PEM: {pub_pem[:30]}...")

try:
    public_key = serialization.load_pem_public_key(pub_pem.encode())
    signature = bytes.fromhex(sig_hex)
    public_key.verify(signature, message.encode(), ec.ECDSA(hashes.SHA256()))
    print("Direct verification: SUCCESS")
except Exception as e:
    print(f"Direct verification FAILED: {repr(e)}")

valid = signature_service.verify_signature(sig_data)
print(f"Service verification: {valid}")
