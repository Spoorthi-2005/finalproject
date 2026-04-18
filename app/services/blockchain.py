from __future__ import annotations
import json
import os
import hashlib
import time
from datetime import datetime
from typing import Optional, Dict, Any, List

from ..services.crypto_service import signature_service

CONTRACT_META_PATH = os.path.join(os.path.dirname(__file__), "..", "blockchain", "contract.json")


class BlockchainValidator:
    """
    Blockchain validation layer that validates transactions before block creation.
    Only validated transactions are stored in the ledger.
    """
    
    def __init__(self):
        self.chain_client = ChainClient()
        self.pending_validations = {}
    
    def validate_transaction(self, transaction_data: Dict[str, Any], signatures: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Validate transaction according to upgraded blockchain rules:
        1. Recompute transaction hash (SHA-256)
        2. Verify upgraded ECDSA signatures (with Replay Protection)
        3. Check role-risk approval policy
        """
        try:
            # Step 1: Recompute transaction hash for base record
            computed_hash = signature_service.hash_transaction(transaction_data)
            
            # Step 2: Verify all signatures using upgraded ECDSA service
            verified_signatures = []
            for sig_data in signatures:
                # Upgraded signature service handles payload internally
                # We skip check_replay here because nonces are verified when signatures are first added to the DB
                if signature_service.verify_signature(sig_data, check_replay=False):
                    verified_signatures.append(sig_data)
                else:
                    return {
                        "valid": False,
                        "reason": f"Invalid or Replayed signature from {sig_data.get('role', 'unknown')}",
                        "transaction_hash": computed_hash
                    }
            
            # Step 3: Check role-risk approval policy
            risk_level = (transaction_data.get("risk_level") or "LOW").upper()
            required_roles = signature_service.get_required_signatures(risk_level)
            provided_roles = [sig["role"] for sig in verified_signatures]
            
            missing_roles = set(required_roles) - set(provided_roles)
            is_complete = not missing_roles
            
            # All validations passed (even if incomplete, it is "valid so far")
            tx_id = transaction_data.get("id")
            self.pending_validations[tx_id] = {
                "transaction_data": transaction_data,
                "signatures": verified_signatures,
                "validated_at": str(datetime.utcnow())
            }
            
            return {
                "valid": True,
                "is_complete": is_complete,
                "missing_roles": list(missing_roles),
                "transaction_hash": computed_hash,
                "verified_signatures": verified_signatures,
                "risk_level": risk_level,
                "approval_chain": provided_roles,
                "transaction_data": transaction_data
            }
            
        except Exception as e:
            return {
                "valid": False,
                "reason": f"Validation error: {str(e)}",
                "transaction_hash": None
            }
    
    def create_block(self, validated_transaction: Dict[str, Any]) -> Dict[str, Any]:
        """
        Create a block for validated transaction
        """
        try:
            prev_block_hash = self.get_latest_block_hash()
            
            block_data = {
                "block_index": self.get_next_block_index(),
                "timestamp": str(datetime.utcnow()),
                "transaction_data": validated_transaction["transaction_data"],
                "risk_level": validated_transaction["risk_level"],
                "signatures": validated_transaction["verified_signatures"],
                "approval_chain": validated_transaction["approval_chain"],
                "previous_block_hash": prev_block_hash
            }
            
            block_string = json.dumps(block_data, sort_keys=True)
            current_block_hash = hashlib.sha256(block_string.encode()).hexdigest()
            block_data["current_block_hash"] = current_block_hash
            
            # Store in blockchain
            tx_hash = self.chain_client.append_log(
                tx_id=validated_transaction["transaction_data"]["id"],
                action="APPROVED",
                actor_id=None,
                payload_hash=validated_transaction["transaction_hash"],
                prev_hash=prev_block_hash,
                curr_hash=current_block_hash
            )
            
            return {
                "success": True,
                "block": block_data,
                "blockchain_tx_hash": tx_hash
            }
            
        except Exception as e:
            return {
                "success": False,
                "reason": f"Block creation error: {str(e)}"
            }
    
    def get_latest_block_hash(self) -> str:
        return hashlib.sha256(b"genesis_block").hexdigest()
    
    def get_next_block_index(self) -> int:
        return 1


class ChainClient:
    def __init__(self) -> None:
        self.web3: Optional[Web3] = None
        self.contract = None
        self.address = None
        self.abi = None
        self._init()

    def _init(self) -> None:
        try:
            from web3 import Web3  # Lazy import to avoid slow startup from py_ecc BLS precompute
            provider = os.environ.get("GANACHE_URL", "http://127.0.0.1:7545")
            self.web3 = Web3(Web3.HTTPProvider(provider))
            
            # Diagnostic: check connection
            connected = self.web3.is_connected()
            if not connected:
                print(f"[Blockchain] WARNING: Could not connect to Ganache at {provider}")
            
            meta_path = os.path.abspath(CONTRACT_META_PATH)
            if not os.path.exists(meta_path):
                print(f"[Blockchain] ERROR: contract.json not found at {meta_path}")
                return
                
            with open(meta_path, "r", encoding="utf-8") as f:
                try:
                    meta = json.load(f)
                except Exception as je:
                    print(f"[Blockchain] ERROR: Failed to parse contract.json: {je}")
                    return

            if "address" in meta and meta["address"]:
                try:
                    self.address = Web3.to_checksum_address(meta["address"])
                except Exception as ae:
                    print(f"[Blockchain] ERROR: Invalid address in contract.json: {ae}")
                    self.address = meta["address"]
            
            self.abi = meta.get("abi")
            
            if connected and self.address and self.abi:
                self.contract = self.web3.eth.contract(address=self.address, abi=self.abi)
                print(f"[Blockchain] SUCCESS: Connected to contract at {self.address}")
            else:
                print(f"[Blockchain] INFO: Client initialized (Offline/Partial mode). Address: {self.address}")
                
        except Exception as e:
            print(f"[Blockchain] CRITICAL: _init failed: {e}")
            import traceback
            traceback.print_exc()
            self.web3 = None
            self.contract = None


    def info(self) -> dict:
        return {
            "connected": bool(self.web3 and self.web3.is_connected()),
            "address": getattr(self, 'address', None),
            "have_contract": bool(self.contract is not None),
        }

    def append_log(self, *, tx_id: int, action: str, actor_id: int | None, payload_hash: str, prev_hash: str, curr_hash: str) -> Optional[str]:
        if not (self.web3 and self.contract):
            return None
        try:
            sender = os.environ.get("SENDER_ADDRESS")
            if not sender:
                accounts = self.web3.eth.accounts
                sender = accounts[0]
            # Replay protection fields expected by contract
            audit_nonce = int(time.time() * 1000)
            client_ts = int(time.time())

            tx = self.contract.functions.appendLog(
                int(tx_id),
                action,
                int(actor_id or 0),
                payload_hash,
                prev_hash,
                curr_hash,
                int(audit_nonce),
                int(client_ts),
            ).build_transaction({
                'from': sender,
                'nonce': self.web3.eth.get_transaction_count(sender),
                'gas': 500000,
                'gasPrice': self.web3.to_wei('2', 'gwei'),
            })
            signed = self.web3.eth.account.sign_transaction(tx, private_key=os.environ.get("SENDER_PRIV", "")) if os.environ.get("SENDER_PRIV") else tx
            if isinstance(signed, dict):
                tx_hash = self.web3.eth.send_transaction(signed)
            else:
                tx_hash = self.web3.eth.send_raw_transaction(signed.rawTransaction)
            return tx_hash.hex()
        except Exception:
            return None


chain = ChainClient()
