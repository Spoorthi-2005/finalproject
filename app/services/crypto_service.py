"""
Role-based digital signature system using ECDSA (SECP256R1) and SHA-256.
Provides compliance with HSM compatibility and replay protection.
"""

import os
import json
import hashlib
import time
import secrets
from typing import Dict, List, Tuple, Optional, Any
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import serialization
from cryptography.exceptions import InvalidSignature


class ECDSASignatureService:
    """ECDSA-based digital signature service for role-based transaction approval"""
    
    def __init__(self, keys_dir: str = "keys"):
        self.keys_dir = keys_dir
        self.ensure_keys_directory()
        self.role_keys = {}
        self.used_nonces = set()  # Simulation of blockchain state for replay protection
        self.load_or_generate_keys()
    
    def ensure_keys_directory(self):
        """Create keys directory if it doesn't exist"""
        if not os.path.exists(self.keys_dir):
            os.makedirs(self.keys_dir)
    
    def load_or_generate_keys(self):
        """Load existing keys or generate new ones for each role using SECP256R1"""
        roles = ["teller", "manager", "admin"]
        
        for role in roles:
            pub_key_path = os.path.join(self.keys_dir, f"{role}_public.pem")
            priv_key_path = os.path.join(self.keys_dir, f"{role}_private.pem")
            
            if os.path.exists(pub_key_path) and os.path.exists(priv_key_path):
                try:
                    with open(priv_key_path, "rb") as f:
                        priv_key_data = f.read()
                    
                    private_key = serialization.load_pem_private_key(
                        priv_key_data,
                        password=None
                    )
                    
                    # Verify it is correct type (ECDSA SECP256R1)
                    if not isinstance(private_key, ec.EllipticCurvePrivateKey):
                        print(f"Key for role {role} is not ECDSA. Regenerating...")
                        self._generate_new_key(role, pub_key_path, priv_key_path)
                        continue

                    # CHECK FOR KEY MISMATCH (Critical Security Fix)
                    public_key_derived = private_key.public_key()
                    with open(pub_key_path, "rb") as f:
                        pub_key_pem_on_disk = f.read()
                    
                    try:
                        public_key_on_disk = serialization.load_pem_public_key(pub_key_pem_on_disk)
                        
                        # Compare DER encoded SubjectPublicKeyInfo
                        der_disk = public_key_on_disk.public_bytes(
                            encoding=serialization.Encoding.DER,
                            format=serialization.PublicFormat.SubjectPublicKeyInfo
                        )
                        der_derived = public_key_derived.public_bytes(
                            encoding=serialization.Encoding.DER,
                            format=serialization.PublicFormat.SubjectPublicKeyInfo
                        )
                        
                        if der_disk != der_derived:
                            print(f"WARNING: Key mismatch for {role} on disk! Regenerating pair...")
                            self._generate_new_key(role, pub_key_path, priv_key_path)
                            continue
                            
                    except Exception as e:
                        print(f"Error validating public key for {role}: {e}. Regenerating...")
                        self._generate_new_key(role, pub_key_path, priv_key_path)
                        continue

                    # If we got here, keys are good
                    self.role_keys[role] = {
                        "private_key": private_key,
                        "public_key": public_key_derived,
                        "public_key_pem": pub_key_pem_on_disk.decode(),
                        "revoked": False
                    }
                except Exception as e:
                    print(f"Failed to load keys for {role}: {e}. Regenerating...")
                    self._generate_new_key(role, pub_key_path, priv_key_path)
            else:
                self._generate_new_key(role, pub_key_path, priv_key_path)

    def _generate_new_key(self, role, pub_path, priv_path):
        # Generate ECDSA SECP256R1 key
        private_key = ec.generate_private_key(ec.SECP256R1())
        public_key = private_key.public_key()
        
        pub_key_pem = public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        )
        priv_key_pem = private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption()
        )
        
        with open(pub_path, "wb") as f: f.write(pub_key_pem)
        with open(priv_path, "wb") as f: f.write(priv_key_pem)
        
        self.role_keys[role] = {
            "private_key": private_key,
            "public_key": public_key,
            "public_key_pem": pub_key_pem.decode(),
            "revoked": False
        }

    def hash_transaction(self, transaction_data: Dict[str, Any]) -> str:
        """Generate SHA-256 hash of transaction data strictly."""
        sorted_keys = sorted(transaction_data.keys())
        transaction_string = "|".join(str(transaction_data[key]) for key in sorted_keys)
        return hashlib.sha256(transaction_string.encode()).hexdigest()

    def sign_transaction(self, role: str, transaction_data: Dict[str, Any], 
                         prediction_hash: str = "", model_hash: str = "") -> Dict[str, Any]:
        """Sign transaction including nonce, feature_hash, prediction_hash, model_hash."""
        if role not in self.role_keys:
            raise ValueError(f"Invalid role: {role}")
        if self.role_keys[role].get("revoked"):
            raise ValueError(f"Key for role {role} is REVOKED")
        
        nonce = secrets.token_hex(16)
        timestamp = str(int(time.time()))
        feature_hash = self.hash_transaction(transaction_data)
        
        # Combined message to sign
        signed_payload = {
            "nonce": nonce,
            "timestamp": timestamp,
            "feature_hash": feature_hash,
            "prediction_hash": prediction_hash,
            "model_hash": model_hash
        }
        
        message = json.dumps(signed_payload, sort_keys=True)
        private_key = self.role_keys[role]["private_key"]
        signature = private_key.sign(message.encode(), ec.ECDSA(hashes.SHA256()))
        
        return {
            "role": role,
            "signature_payload": signed_payload,
            "signature": signature.hex(),
            "public_key": self.role_keys[role]["public_key_pem"]
        }

    def verify_signature(self, signature_data: Dict[str, Any], check_replay: bool = True) -> bool:
        """Verify signature and optionally check for replay protection."""
        try:
            sig_hex = signature_data.get("signature")
            pub_pem = signature_data.get("public_key")
            payload = signature_data.get("signature_payload")
            
            if not all([sig_hex, pub_pem, payload]):
                return False
            
            # Replay Protection: Check nonce if requested
            nonce = payload.get("nonce")
            if check_replay and nonce in self.used_nonces:
                print(f"REPLAY DETECTED: Nonce {nonce} already used!")
                return False
            
            # Load public key
            public_key = serialization.load_pem_public_key(pub_pem.encode())
            
            # Verify signature
            message = json.dumps(payload, sort_keys=True)
            signature = bytes.fromhex(sig_hex)
            public_key.verify(signature, message.encode(), ec.ECDSA(hashes.SHA256()))
            
            # Mark nonce as used only if we were checking replay
            if check_replay:
                self.used_nonces.add(nonce)
            return True
        except (InvalidSignature, Exception) as e:
            print(f"Verification fail: {e}")
            return False

    def get_public_key(self, role: str) -> str:
        """Get the PEM-encoded public key for a specific role."""
        if role not in self.role_keys:
            return ""
        return self.role_keys[role]["public_key_pem"]

    def revoke_key(self, role: str):
        if role in self.role_keys:
            self.role_keys[role]["revoked"] = True
            print(f"Key for {role} has been REVOKED")

    def get_required_signatures(self, risk_level: str) -> List[str]:
        risk_level = risk_level.upper()
        if risk_level == "LOW":
            return ["teller"]
        elif risk_level == "MEDIUM":
            return ["teller", "manager"]
        elif risk_level == "HIGH":
            return ["teller", "manager", "admin"]
        return ["admin"]


# Global signature service instance
signature_service = ECDSASignatureService()
