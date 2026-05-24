// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/**
 * @title OmniStaking
 * @notice Staking and rewards contract for OmniMesh compute nodes
 * @dev Nodes stake OMNI tokens to participate in the network and earn rewards
 */
contract OmniStaking {
    // ─── Types ──────────────────────────────────────────────────────

    struct Node {
        address owner;
        uint256 stakedAmount;
        uint256 rewardDebt;
        uint256 lastUpdateTime;
        uint256 tasksCompleted;
        uint256 tasksFailed;
        uint256 reputationScore; // 0-10000 (100.00%)
        bool isActive;
    }

    struct RewardInfo {
        uint256 accRewardPerShare;
        uint256 lastRewardTime;
        uint256 rewardPerSecond;
    }

    // ─── State ──────────────────────────────────────────────────────

    // OMNI token address
    address public immutable omniToken;

    // Node ID => Node
    mapping(bytes32 => Node) public nodes;

    // Total staked across all nodes
    uint256 public totalStaked;

    // Active node count
    uint256 public activeNodeCount;

    // Reward info
    RewardInfo public rewardInfo;

    // Minimum stake to participate
    uint256 public minStake = 1000 * 1e18; // 1000 OMNI

    // Owner
    address public owner;

    // ─── Events ─────────────────────────────────────────────────────

    event NodeRegistered(bytes32 indexed nodeId, address indexed owner, uint256 stake);
    event NodeDeactivated(bytes32 indexed nodeId);
    event RewardClaimed(bytes32 indexed nodeId, uint256 amount);
    event TaskRecorded(bytes32 indexed nodeId, bool success);
    event StakeAdded(bytes32 indexed nodeId, uint256 amount);

    // ─── Errors ─────────────────────────────────────────────────────

    error InsufficientStake(uint256 provided, uint256 required);
    error NodeNotActive(bytes32 nodeId);
    error NoRewards(bytes32 nodeId);

    // ─── Constructor ────────────────────────────────────────────────

    constructor(address _omniToken) {
        omniToken = _omniToken;
        owner = msg.sender;
        rewardInfo.rewardPerSecond = 0.01 * 1e18; // 0.01 OMNI/sec
    }

    // ─── External Functions ─────────────────────────────────────────

    function registerNode(bytes32 nodeId, uint256 stakeAmount) external {
        if (stakeAmount < minStake) revert InsufficientStake(stakeAmount, minStake);

        nodes[nodeId] = Node({
            owner: msg.sender,
            stakedAmount: stakeAmount,
            rewardDebt: 0,
            lastUpdateTime: block.timestamp,
            tasksCompleted: 0,
            tasksFailed: 0,
            reputationScore: 10000, // 100%
            isActive: true
        });

        totalStaked += stakeAmount;
        activeNodeCount++;

        emit NodeRegistered(nodeId, msg.sender, stakeAmount);
    }

    function recordTask(bytes32 nodeId, bool success) external {
        Node storage node = nodes[nodeId];
        if (!node.isActive) revert NodeNotActive(nodeId);

        _updateRewards(nodeId);

        if (success) {
            node.tasksCompleted++;
            node.reputationScore = min(10000, node.reputationScore + 10);
        } else {
            node.tasksFailed++;
            node.reputationScore = node.reputationScore > 100 ? node.reputationScore - 100 : 0;
        }

        emit TaskRecorded(nodeId, success);
    }

    function claimReward(bytes32 nodeId) external {
        Node storage node = nodes[nodeId];
        if (!node.isActive) revert NodeNotActive(nodeId);

        _updateRewards(nodeId);
        uint256 reward = node.rewardDebt;
        if (reward == 0) revert NoRewards(nodeId);

        node.rewardDebt = 0;
        // Transfer reward (simplified)
        emit RewardClaimed(nodeId, reward);
    }

    function deactivateNode(bytes32 nodeId) external {
        Node storage node = nodes[nodeId];
        require(msg.sender == node.owner || msg.sender == owner);

        _updateRewards(nodeId);
        node.isActive = false;
        totalStaked -= node.stakedAmount;
        activeNodeCount--;

        emit NodeDeactivated(nodeId);
    }

    // ─── Internal ───────────────────────────────────────────────────

    function _updateRewards(bytes32 nodeId) internal {
        Node storage node = nodes[nodeId];
        if (totalStaked > 0) {
            uint256 timeDelta = block.timestamp - rewardInfo.lastRewardTime;
            uint256 reward = timeDelta * rewardInfo.rewardPerSecond;
            rewardInfo.accRewardPerShare += (reward * 1e18) / totalStaked;
        }
        rewardInfo.lastRewardTime = block.timestamp;
        node.rewardDebt = (node.stakedAmount * rewardInfo.accRewardPerShare) / 1e18 - node.rewardDebt;
        node.lastUpdateTime = block.timestamp;
    }

    // ─── View Functions ─────────────────────────────────────────────

    function getNodeInfo(bytes32 nodeId) external view returns (Node memory) {
        return nodes[nodeId];
    }

    function getReputation(bytes32 nodeId) external view returns (uint256) {
        return nodes[nodeId].reputationScore;
    }

    function pendingReward(bytes32 nodeId) external view returns (uint256) {
        Node storage node = nodes[nodeId];
        uint256 accReward = rewardInfo.accRewardPerShare;
        if (totalStaked > 0 && block.timestamp > rewardInfo.lastRewardTime) {
            uint256 timeDelta = block.timestamp - rewardInfo.lastRewardTime;
            uint256 reward = timeDelta * rewardInfo.rewardPerSecond;
            accReward += (reward * 1e18) / totalStaked;
        }
        return (node.stakedAmount * accReward) / 1e18 - node.rewardDebt;
    }

    function min(uint256 a, uint256 b) internal pure returns (uint256) {
        return a < b ? a : b;
    }
}
