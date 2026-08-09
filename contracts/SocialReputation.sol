// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/**
 * @title SocialReputation
 * @notice On-chain anchoring + public verification for off-chain reputation scores.
 *
 * The graph-analysis pipeline (Python) computes a manipulation-resistant
 * EigenTrust reputation score for every account and emits a SHA-256 "evidence
 * hash" over the record (score, trust, bot probability, schema version). This
 * contract stores that evidence on-chain so that:
 *
 *   1. any party can publicly verify a user's reputation history, and
 *   2. any off-chain tampering is detectable by recomputing the hash and
 *      comparing it against the anchored value.
 *
 * Only the designated oracle (the analysis service) may write; anyone may read.
 *
 * Scores are stored in "basis points" scaled to [-10000, 10000], i.e. a score of
 * 87.34% is stored as 8734.
 */
contract SocialReputation {
    uint256 public constant SCORE_SCALE = 100;   // score -> basis points (x100)

    struct ReputationRecord {
        uint256 timestamp;
        int256 score;          // basis points, [-10000, 10000]
        bytes32 evidenceHash;  // SHA-256 of the off-chain reputation record
        string source;         // algorithm/schema tag, e.g. "eigentrust-v1"
    }

    struct UserReputation {
        address owner;
        int256 latestScore;
        bytes32 latestEvidenceHash;
        uint256 lastUpdated;
        uint256 recordCount;
        mapping(uint256 => ReputationRecord) records; // indexed from 0
    }

    mapping(address => UserReputation) private reputations;

    address public immutable owner;
    address public oracle;

    event ReputationUpdated(
        address indexed user,
        uint256 indexed timestamp,
        int256 score,
        bytes32 evidenceHash,
        string source
    );
    event OracleChanged(address indexed oldOracle, address indexed newOracle);

    error NotOracle();
    error ScoreOutOfRange();
    error NoRecords();

    modifier onlyOracle() {
        if (msg.sender != oracle) revert NotOracle();
        _;
    }

    constructor(address oracle_) {
        owner = msg.sender;
        oracle = oracle_;
    }

    /// @notice Change the authorized oracle (owner only).
    function setOracle(address newOracle) external {
        require(msg.sender == owner, "only owner");
        emit OracleChanged(oracle, newOracle);
        oracle = newOracle;
    }

    /**
     * @notice Anchor a new reputation score + evidence hash for `user`.
     * @param user        Address the score belongs to (mapped from user id off-chain)
     * @param score       Score in basis points within [-10000, 10000]
     * @param evidenceHash SHA-256 of the off-chain reputation record
     * @param source      Algorithm tag, e.g. "eigentrust-v1"
     */
    function updateReputation(
        address user,
        int256 score,
        bytes32 evidenceHash,
        string calldata source
    ) external onlyOracle {
        if (score < -int256(SCORE_SCALE) * 100 || score > int256(SCORE_SCALE) * 100) {
            revert ScoreOutOfRange();
        }

        UserReputation storage u = reputations[user];
        uint256 idx = u.recordCount;
        u.records[idx] = ReputationRecord({
            timestamp: block.timestamp,
            score: score,
            evidenceHash: evidenceHash,
            source: source
        });
        u.recordCount = idx + 1;
        u.latestScore = score;
        u.latestEvidenceHash = evidenceHash;
        u.lastUpdated = block.timestamp;
        if (u.owner == address(0)) {
            u.owner = user;
        }

        emit ReputationUpdated(user, block.timestamp, score, evidenceHash, source);
    }

    /// @notice Latest reputation for `user`.
    function getLatestReputation(address user)
        external
        view
        returns (int256 score, bytes32 evidenceHash, uint256 timestamp, string memory source)
    {
        UserReputation storage u = reputations[user];
        if (u.recordCount == 0) revert NoRecords();
        ReputationRecord storage r = u.records[u.recordCount - 1];
        return (r.score, r.evidenceHash, r.timestamp, r.source);
    }

    /// @notice Number of anchored records for `user`.
    function getRecordCount(address user) external view returns (uint256) {
        return reputations[user].recordCount;
    }

    /// @notice A specific anchored record for `user`.
    function getRecord(address user, uint256 index)
        external
        view
        returns (uint256 timestamp, int256 score, bytes32 evidenceHash, string memory source)
    {
        ReputationRecord storage r = reputations[user].records[index];
        return (r.timestamp, r.score, r.evidenceHash, r.source);
    }

    /// @notice Full reputation history for `user` (most recent first).
    function getReputationHistory(address user)
        external
        view
        returns (ReputationRecord[] memory)
    {
        UserReputation storage u = reputations[user];
        uint256 count = u.recordCount;
        if (count == 0) revert NoRecords();
        ReputationRecord[] memory hist = new ReputationRecord[](count);
        for (uint256 i = 0; i < count; i++) {
            hist[i] = u.records[i];
        }
        return hist;
    }

    /// @notice Summary struct for the verifier dashboard.
    function getUser(address user)
        external
        view
        returns (
            address ownerAddr,
            int256 latestScore,
            bytes32 latestEvidenceHash,
            uint256 lastUpdated,
            uint256 recordCount
        )
    {
        UserReputation storage u = reputations[user];
        return (u.owner, u.latestScore, u.latestEvidenceHash, u.lastUpdated, u.recordCount);
    }
}
