# OmniMesh — Architecture

## System Overview

OmniMesh is a decentralized AI compute network that distributes ML workloads across global nodes with token incentives, fault tolerance, and privacy-preserving inference.

```
┌─────────────────────────────────────────────────────────────────┐
│                      OmniMesh Platform                          │
├────────────┬────────────┬────────────┬──────────────────────────┤
│  Core      │  Network   │  Scheduler │  Marketplace             │
│  Engine    │  Layer     │  Layer     │  Layer                   │
├────────────┼────────────┼────────────┼──────────────────────────┤
│ Compute    │ MeshNode   │ Matchmaker │ Pricing Engine           │
│ Engine     │ Discovery  │ Policies   │ Bidding Auction          │
│ Task Mgmt  │ Protocol   │ Scoring    │ Token Settlement         │
│ Resources  │ DHT/Kad    │ Affinity   │ Order Matching           │
├────────────┴────────────┴────────────┴──────────────────────────┤
│  Privacy Layer: TEE (SGX/SEV) · E2E Encryption · ZK Proofs    │
├─────────────────────────────────────────────────────────────────┤
│                    REST API (FastAPI)                            │
├─────────────────────────────────────────────────────────────────┤
│              Smart Contracts (Solidity)                          │
│         OmniStaking    ComputeMarketplace                       │
└─────────────────────────────────────────────────────────────────┘
```

## Core Components

### Compute Engine
- Task submission, scheduling, and lifecycle management
- Resource pool tracking (GPU, CPU, RAM, network)
- Priority-based queue with retry logic
- Event-driven callbacks for task completion

### Network Layer
- **MeshNode**: Individual compute node with capabilities and reputation
- **NodeDiscovery**: DHT-based peer discovery (Kademlia-inspired)
- **MeshProtocol**: P2P message protocol with serialization and deduplication

### Scheduler
- **Matchmaker**: Multi-factor task-to-node matching
- Policies: Cost Optimal, Performance, Balanced, Region Affinity, Reputation First
- Scoring: resource fit (25%), reputation (25%), cost (20%), latency (20%), region (10%)

### Marketplace
- **PricingEngine**: Dynamic pricing with supply/demand factors
- **BidAuction**: Reverse auction for compute resources
- Token-based settlement with platform fees

### Privacy
- **TEEManager**: Trusted Execution Environments (SGX, SEV, Nitro)
- **EncryptionEngine**: E2E encryption with AES-256-GCM
- Attestation verification for secure inference

## Data Flow

```
User submits Task
    ↓
Engine assigns to Scheduler
    ↓
Matchmaker finds best Node (scoring)
    ↓
Task encrypted and sent to Node
    ↓
Node executes in TEE (secure enclave)
    ↓
Result encrypted and returned
    ↓
Engine verifies and delivers to User
    ↓
Node earns OMNI tokens
```
