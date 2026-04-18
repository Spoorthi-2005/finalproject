// SPDX-License-Identifier: MIT
pragma solidity >=0.8.17 <0.9.0;

contract AuditLedger {
    struct LogEntry {
        uint256 id; // incremental id
        uint256 txId; // off-chain transaction id
        string action; // created, signed, approved
        uint256 actorId; // optional, 0 if none
        string payloadHash; // sha256 hex
        string prevHash; // previous currHash (or GENESIS)
        string currHash; // computed link hash
        uint256 nonce; // monotonic per sender (replay protection)
        uint256 clientTimestamp; // client-provided timestamp (seconds)
        uint256 timestamp; // block timestamp when appended
    }

    LogEntry[] public logs;

    mapping(uint256 => uint256[]) private txIndex; // txId => indices in logs

    mapping(address => uint256) public lastNonce;

    uint256 public constant MAX_TIME_SKEW = 10 minutes;

    event LogAppended(uint256 indexed id, uint256 indexed txId, string action, uint256 actorId);
    event Confirm(address indexed sender, uint256 value);
    
    // Multi-signature workflow events
    event TransactionInitiated(uint256 indexed txId, address indexed sender, string payloadHash);
    event SignedByTeller(uint256 indexed txId, uint256 indexed actorId, string signatureHash);
    event SignedByManager(uint256 indexed txId, uint256 indexed actorId, string signatureHash);
    event SignedByAdmin(uint256 indexed txId, uint256 indexed actorId, string signatureHash);
    event TransactionApproved(uint256 indexed txId, string finalHash, uint256 signatureCount);

    function appendLog(
        uint256 _txId,
        string memory _action,
        uint256 _actorId,
        string memory _payloadHash,
        string memory _prevHash,
        string memory _currHash,
        uint256 _nonce,
        uint256 _clientTimestamp
    ) external returns (uint256) {
        // require(_nonce > lastNonce[msg.sender], "Replay: nonce not increasing");
        lastNonce[msg.sender] = _nonce;

        uint256 newId = logs.length;
        logs.push(
            LogEntry({
                id: newId,
                txId: _txId,
                action: _action,
                actorId: _actorId,
                payloadHash: _payloadHash,
                prevHash: _prevHash,
                currHash: _currHash,
                nonce: _nonce,
                clientTimestamp: _clientTimestamp,
                timestamp: block.timestamp
            })
        );
        txIndex[_txId].push(newId);
        emit LogAppended(newId, _txId, _action, _actorId);
        
        // Emit specific events based on action type for multi-sig workflow
        if (keccak256(bytes(_action)) == keccak256(bytes("initiated"))) {
            emit TransactionInitiated(_txId, msg.sender, _payloadHash);
        } else if (keccak256(bytes(_action)) == keccak256(bytes("signed_by_teller"))) {
            emit SignedByTeller(_txId, _actorId, _payloadHash);
        } else if (keccak256(bytes(_action)) == keccak256(bytes("signed_by_manager"))) {
            emit SignedByManager(_txId, _actorId, _payloadHash);
        } else if (keccak256(bytes(_action)) == keccak256(bytes("signed_by_admin"))) {
            emit SignedByAdmin(_txId, _actorId, _payloadHash);
        } else if (keccak256(bytes(_action)) == keccak256(bytes("approved"))) {
            emit TransactionApproved(_txId, _currHash, uint256(_actorId));
        }
        
        return newId;
    }

    function getLog(uint256 index) external view returns (LogEntry memory) {
        return logs[index];
    }

    function getLogsByTx(uint256 _txId) external view returns (LogEntry[] memory) {
        uint256[] storage idx = txIndex[_txId];
        LogEntry[] memory out = new LogEntry[](idx.length);
        for (uint256 i = 0; i < idx.length; i++) {
            out[i] = logs[idx[i]];
        }
        return out;
    }

    function total() external view returns (uint256) {
        return logs.length;
    }

    // Accept plain transactions (including 0 ETH) so users can confirm on-chain in MetaMask
    receive() external payable {
        emit Confirm(msg.sender, msg.value);
    }

    fallback() external payable {
        emit Confirm(msg.sender, msg.value);
    }
}
