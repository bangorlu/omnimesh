<p align="center">
  <img src="https://img.shields.io/badge/Decentralized_AI-Compute-00d4aa?style=flat-square" alt="Decentralized AI">
  <img src="https://img.shields.io/badge/Token_Incentives-OMNI-blue?style=flat-square" alt="Token Incentives">
  <img src="https://img.shields.io/badge/License-MIT-green?style=flat-square" alt="MIT">
  <img src="https://img.shields.io/badge/Python-3.11+-yellow?style=flat-square" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/Tests-Passing-brightgreen?style=flat-square" alt="Tests">
  <img src="https://img.shields.io/badge/Solidity-0.8.20-363636?style=flat-square" alt="Solidity">
</p>

# 🌐 OmniMesh

**Decentralized AI Compute Network**

OmniMesh distributes ML workloads across a global network of compute nodes. Node operators earn OMNI tokens for contributing GPU/CPU resources, while users get affordable, scalable, and privacy-preserving AI inference and training.

## Why OmniMesh?

- 🖥️ **Distributed Compute** — Tap into idle GPUs worldwide
- 💰 **Token Incentives** — Earn OMNI for contributing resources
- 🔒 **Privacy-First** — TEE-secured inference, E2E encryption
- ⚡ **Smart Scheduling** — Multi-factor matching for optimal placement
- 🏪 **Marketplace** — Dynamic pricing with spot/reserved/on-demand models

## Architecture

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
│  Privacy: TEE (SGX/SEV) · E2E Encryption · Attestation        │
├─────────────────────────────────────────────────────────────────┤
│                    REST API (FastAPI)                            │
├─────────────────────────────────────────────────────────────────┤
│         OmniStaking    ComputeMarketplace                       │
└─────────────────────────────────────────────────────────────────┘
```

## Quick Start

```bash
pip install omnimesh
```

### Submit a Task

```python
from omnimesh.core import ComputeEngine, Task, TaskRequirements

engine = ComputeEngine()
task = Task(
    name="llama-inference",
    model="meta-llama/Llama-3-8B",
    input_data=b'{"prompt": "Hello world"}',
    requirements=TaskRequirements(gpu_memory_mb=16000, gpu_count=1),
)
task_id = engine.submit(task)
result = engine.wait_for_result(task_id)
```

### Register a Node

```python
from omnimesh.network import MeshNode
from omnimesh.core import ResourcePool, GPUResource, GPUArchitecture

node = MeshNode(
    name="my-gpu-server",
    resources=ResourcePool(
        node_id="node-1",
        gpus=[GPUResource(
            device_id="gpu-0", name="NVIDIA H100",
            architecture=GPUArchitecture.NVIDIA_HOPPER,
            memory_total_mb=80000, memory_free_mb=78000,
            compute_capability="9.0",
        )],
    ),
    region="us-east-1",
)
engine.register_node(node.resources)
```

### Get a Price Quote

```python
from omnimesh.marketplace import PricingEngine

pricing = PricingEngine()
quote = pricing.get_quote(gpu_hours=2, gpu_type="H100", region="us-east-1")
print(f"Estimated cost: {quote.total_estimated:.4f} OMNI")
```

## Modules

| Module | Description |
|--------|-------------|
| `omnimesh.core` | Compute engine, task management, resource tracking |
| `omnimesh.network` | P2P mesh networking, node discovery, protocol |
| `omnimesh.scheduler` | Multi-factor task-to-node matching |
| `omnimesh.marketplace` | Dynamic pricing, bidding, token settlement |
| `omnimesh.privacy` | TEE management, E2E encryption, attestation |
| `omnimesh.api` | FastAPI REST API |

## Smart Contracts

### OmniStaking.sol
- Node staking with OMNI tokens
- Reputation tracking (0-100%)
- Reward distribution based on tasks completed
- Minimum stake: 1,000 OMNI

### ComputeMarketplace.sol
- On-chain compute resource listings
- Order creation and fulfillment
- Platform fee: 2.5%
- Provider reputation integration

## Testing

```bash
pytest
pytest --cov=omnimesh
```

## Docker

```bash
docker build -t omnimesh .
docker run -p 8000:8000 omnimesh
```

## Project Structure

```
omnimesh/
├── omnimesh/
│   ├── core/           # Compute engine, tasks, resources
│   ├── network/        # P2P networking, discovery, protocol
│   ├── scheduler/      # Task scheduling and matching
│   ├── marketplace/    # Pricing, bidding, settlement
│   ├── privacy/        # TEE, encryption, attestation
│   └── api/            # FastAPI REST API
├── contracts/          # Solidity smart contracts
├── tests/              # Test suite
└── docs/               # Documentation
```

## License

MIT License — see [LICENSE](LICENSE) for details.

---

<p align="center">
  <b>Decentralized AI compute for everyone.</b>
</p>
