import json
import os
from web3 import Web3

def deploy():
    w3 = Web3(Web3.HTTPProvider('http://127.0.0.1:7545'))
    if not w3.is_connected():
        print("Failed to connect to Ganache")
        return

    # Load compiled contract
    build_path = 'build/contracts/AuditLedger.json'
    with open(build_path, 'r') as f:
        contract_data = json.load(f)

    abi = contract_data['abi']
    bytecode = contract_data['bytecode']

    # Set up account
    account = w3.eth.accounts[0]
    w3.eth.default_account = account

    # Create contract instance
    AuditLedger = w3.eth.contract(abi=abi, bytecode=bytecode)

    # Deploy
    print("Deploying contract...")
    tx_hash = AuditLedger.constructor().transact()
    tx_receipt = w3.eth.wait_for_transaction_receipt(tx_hash)

    address = tx_receipt.contractAddress
    print(f"Contract deployed at: {address}")

    # Save to app/blockchain/contract.json
    dest_path = 'app/blockchain/contract.json'
    os.makedirs(os.path.dirname(dest_path), exist_ok=True)
    with open(dest_path, 'w') as f:
        json.dump({
            "address": address,
            "abi": abi
        }, f, indent=2)
    print(f"Saved metadata to {dest_path}")

if __name__ == "__main__":
    deploy()
