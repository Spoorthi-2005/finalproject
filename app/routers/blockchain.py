import json
import os
from fastapi import APIRouter, HTTPException, Body
from pydantic import BaseModel
from typing import Optional, Dict, Any
from ..services.blockchain import chain

router = APIRouter(prefix="/blockchain", tags=["blockchain"])

CONTRACT_JSON_PATH = os.path.join(
    os.path.dirname(__file__), "..", "blockchain", "contract.json"
)


def _compile_auditledger() -> tuple[list, str]:
    """Compile contracts/AuditLedger.sol and return (abi, bytecode_hex_with_0x)."""
    import subprocess
    import sys

    sol_path = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "..", "contracts", "AuditLedger.sol")
    )
    if not os.path.exists(sol_path):
        raise HTTPException(status_code=500, detail=f"Contract source not found: {sol_path}")

    try:
        import solcx
        installed = solcx.get_installed_solc_versions()
        if not any(str(v) == "0.8.17" for v in installed):
            solcx.install_solc("0.8.17", show_progress=False)
        solcx.set_solc_version("0.8.17")
    except ImportError:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "py-solc-x", "-q"])
        import solcx
        try:
            solcx.install_solc("0.8.17", show_progress=False)
        except Exception:
            try:
                solcx.install_solc("0.8.17")
            except Exception as e:
                raise HTTPException(status_code=500, detail=f"Failed to install Solidity compiler: {e}")
        solcx.set_solc_version("0.8.17")
    with open(sol_path, "r", encoding="utf-8") as f:
        source = f.read()

    standard_json = {
        "language": "Solidity",
        "sources": {"AuditLedger.sol": {"content": source}},
        "settings": {
            "optimizer": {"enabled": True, "runs": 200},
            "viaIR": True,
            "outputSelection": {"*": {"*": ["abi", "evm.bytecode"]}}
        }
    }
    compiled = solcx.compile_standard(standard_json, solc_version="0.8.17")
    key = "AuditLedger"
    contract_data = compiled["contracts"]["AuditLedger.sol"][key]
    abi = contract_data["abi"]
    bytecode = contract_data["evm"]["bytecode"]["object"]
    if not bytecode.startswith("0x"):
        bytecode = "0x" + bytecode
    return abi, bytecode


@router.get("/info")
def info():
    return chain.info()


@router.get("/meta")
def meta():
    return {"address": getattr(chain, 'address', None), "abi": getattr(chain, 'abi', None)}


@router.get("/artifact")
def artifact():
    """Return fresh ABI + bytecode for MetaMask deploy page (prevents stale hardcoded ABI/BYTECODE)."""
    try:
        abi, bytecode = _compile_auditledger()
        return {"abi": abi, "bytecode": bytecode}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


class SetAddressRequest(BaseModel):
    address: str


@router.post("/set-address")
def set_address(req: SetAddressRequest):
    """Update contract.json with a newly deployed contract address."""
    try:
        meta_path = os.path.abspath(CONTRACT_JSON_PATH)
        with open(meta_path, "r") as f:
            data = json.load(f)
        data["address"] = req.address
        with open(meta_path, "w") as f:
            json.dump(data, f, indent=2)
        # Reinitialise chain client live
        chain._init()
        return {"ok": True, "address": req.address}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/deploy")
def deploy_contract():
    """Deploy AuditLedger to Ganache using web3.py and update contract.json."""
    try:
        from web3 import Web3
        import subprocess
        import sys

        ganache_url = os.environ.get("GANACHE_URL", "http://127.0.0.1:7545")
        w3 = Web3(Web3.HTTPProvider(ganache_url))
        if not w3.is_connected():
            raise HTTPException(status_code=503, detail=f"Cannot connect to Ganache at {ganache_url}")

        accounts = w3.eth.accounts
        if not accounts:
            raise HTTPException(status_code=503, detail="No accounts in Ganache")
        deployer = accounts[0]

        meta_path = os.path.abspath(CONTRACT_JSON_PATH)
        with open(meta_path, "r") as f:
            meta = json.load(f)
        abi = meta["abi"]

        # Compile the contract with fallback if solcx install fails
        try:
            abi, bytecode_hex = _compile_auditledger()
            bytecode = bytecode_hex[2:] if bytecode_hex.startswith("0x") else bytecode_hex
        except Exception as comp_err:
            # Fallback: try using existing compiled bytecode if available, else surface error
            try:
                meta_path = os.path.abspath(CONTRACT_JSON_PATH)
                with open(meta_path, "r") as f:
                    meta = json.load(f)
                abi = meta["abi"]
                bytecode = meta.get("bytecode")
                if not bytecode:
                    raise HTTPException(status_code=500, detail=f"Contract compilation failed and no existing bytecode found: {comp_err}")
                bytecode = bytecode[2:] if bytecode.startswith("0x") else bytecode
            except Exception:
                raise HTTPException(status_code=500, detail=f"Contract compilation failed: {comp_err}")

        # Deploy
        contract = w3.eth.contract(abi=abi, bytecode=bytecode)
        tx_hash = contract.constructor().transact({"from": deployer, "gas": 3_000_000})
        receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=60)
        address = receipt.contractAddress

        # Save
        meta["address"] = address
        meta["abi"] = abi
        meta["bytecode"] = "0x" + bytecode  # Store for fallback
        with open(meta_path, "w") as f:
            json.dump(meta, f, indent=2)

        # Reinit live
        chain._init()

        return {"ok": True, "address": address, "tx_hash": tx_hash.hex(), "gas_used": receipt.gasUsed}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Deployment failed: {str(e)}")


class AnchorLogRequest(BaseModel):
    tx_id: int
    action: str
    actor_id: Optional[int] = 0
    payload_hash: str
    prev_hash: str
    curr_hash: str


@router.post("/anchor-log")
def anchor_log(req: AnchorLogRequest):
    """Fallback: Store the log on the blockchain using the backend's funded account."""
    try:
        tx_hash = chain.append_log(
            tx_id=req.tx_id,
            action=req.action,
            actor_id=req.actor_id,
            payload_hash=req.payload_hash,
            prev_hash=req.prev_hash,
            curr_hash=req.curr_hash
        )
        if not tx_hash:
            raise HTTPException(status_code=500, detail="Backend anchoring failed (check Ganache connectivity)")
        
        return {"ok": True, "tx_hash": tx_hash}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
