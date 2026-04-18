"""
Compile AuditLedger.sol using py-solc-x and deploy to Ganache.
Updates app/blockchain/contract.json with new address.

Usage:
    python scripts/compile_and_deploy.py
"""
import json
import os
import sys


CONTRACT_SOL = os.path.join(
    os.path.dirname(__file__), "..", "contracts", "AuditLedger.sol"
)
CONTRACT_JSON = os.path.join(
    os.path.dirname(__file__), "..", "app", "blockchain", "contract.json"
)
GANACHE_URL = os.environ.get("GANACHE_URL", "http://127.0.0.1:7545")


def install_solc():
    try:
        import solcx
        installed = solcx.get_installed_solc_versions()
        target = "0.8.17"
        if not any(str(v) == target for v in installed):
            print(f"📥 Installing solc {target}...")
            solcx.install_solc(target)
        solcx.set_solc_version(target)
        print(f"✅ solc {target} ready")
        return solcx
    except ImportError:
        print("📥 Installing py-solc-x...")
        import subprocess
        subprocess.check_call([sys.executable, "-m", "pip", "install", "py-solc-x", "-q"])
        import solcx
        solcx.install_solc("0.8.17")
        solcx.set_solc_version("0.8.17")
        return solcx


def compile_contract(solcx):
    print(f"\n🔨 Compiling {CONTRACT_SOL}...")
    with open(CONTRACT_SOL, "r") as f:
        source = f.read()

    # Use istanbul EVM for Ganache compatibility (avoids PUSH0 opcode issues)
    compiled = solcx.compile_source(
        source,
        output_values=["abi", "bin"],
        solc_version="0.8.17",
        evm_version="istanbul",
        optimize=True,
        optimize_runs=200,
    )
    # Key is like '<stdin>:AuditLedger'
    key = next(k for k in compiled if "AuditLedger" in k)
    abi = compiled[key]["abi"]
    bytecode = compiled[key]["bin"]
    print(f"✅ Compiled. Bytecode length: {len(bytecode)} chars")
    return abi, bytecode


def deploy(w3, abi, bytecode, deployer):
    print(f"\n📦 Deploying to Ganache ({GANACHE_URL})...")
    contract = w3.eth.contract(abi=abi, bytecode=bytecode)
    tx_hash = contract.constructor().transact({"from": deployer, "gas": 3_000_000})
    receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=60)
    return receipt.contractAddress, tx_hash.hex(), receipt.gasUsed


def main():
    # 1. Connect to Ganache
    try:
        from web3 import Web3
    except ImportError:
        print("❌ web3 not installed. Run: pip install web3")
        sys.exit(1)

    w3 = Web3(Web3.HTTPProvider(GANACHE_URL))
    if not w3.is_connected():
        print(f"❌ Cannot connect to Ganache at {GANACHE_URL}")
        print("   Please make sure Ganache is running!")
        sys.exit(1)

    accounts = w3.eth.accounts
    deployer = accounts[0]
    balance = w3.from_wei(w3.eth.get_balance(deployer), "ether")
    print(f"✅ Connected to Ganache")
    print(f"   Deployer : {deployer}")
    print(f"   Balance  : {balance} ETH")

    # 2. Compile
    solcx = install_solc()
    abi, bytecode = compile_contract(solcx)

    # 3. Deploy
    address, tx_hash, gas_used = deploy(w3, abi, bytecode, deployer)
    print(f"\n✅ SUCCESS! AuditLedger deployed")
    print(f"   Address  : {address}")
    print(f"   TX Hash  : {tx_hash}")
    print(f"   Gas Used : {gas_used:,}")

    # 4. Update contract.json
    with open(CONTRACT_JSON, "r") as f:
        data = json.load(f)
    data["address"] = address
    data["abi"] = abi
    with open(CONTRACT_JSON, "w") as f:
        json.dump(data, f, indent=2)

    print(f"\n✅ contract.json updated → {address}")
    print("\n🔄 Now RESTART the server:")
    print("   python -m app.main")


if __name__ == "__main__":
    main()
