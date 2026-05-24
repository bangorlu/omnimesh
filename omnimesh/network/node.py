"""Mesh node — individual compute node in the OmniMesh network."""

from __future__ import annotations

import hashlib
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from omnimesh.core.resources import ResourcePool, GPUResource, CPUResource


class NodeStatus(Enum):
    """Node operational status."""
    ONLINE = "online"
    OFFLINE = "offline"
    BUSY = "busy"
    MAINTENANCE = "maintenance"
    SYNCING = "syncing"


@dataclass
class MeshNode:
    """A compute node in the OmniMesh network.

    Each node advertises its resources, participates in task scheduling,
    and earns tokens for completed work.

    Example:
        >>> node = MeshNode(
        ...     name="gpu-server-1",
        ...     resources=ResourcePool(node_id="node-1", gpus=[...]),
        ...     region="us-east-1",
        ... )
        >>> node.heartbeat()
    """
    name: str
    resources: ResourcePool
    region: str = "us-east-1"
    node_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    status: NodeStatus = NodeStatus.ONLINE
    owner: str = ""
    endpoint: str = ""               # gRPC/HTTP endpoint
    public_key: bytes = b""
    staked_tokens: float = 0.0       # Staked OMNI tokens
    earned_tokens: float = 0.0       # Total earned
    uptime_seconds: float = 0.0
    last_seen: float = field(default_factory=time.time)
    capabilities: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        self.resources.node_id = self.node_id

    @property
    def is_available(self) -> bool:
        """Check if node can accept new tasks."""
        return (
            self.status == NodeStatus.ONLINE
            and self.resources.is_healthy
        )

    @property
    def reputation(self) -> float:
        """Node reputation score (0-100)."""
        return self.resources.reputation_score

    def heartbeat(self) -> None:
        """Send heartbeat to keep node active."""
        self.last_seen = time.time()
        self.resources.record_heartbeat()

    def go_offline(self) -> None:
        """Mark node as offline."""
        self.status = NodeStatus.OFFLINE
        self.resources.is_online = False

    def start_maintenance(self) -> None:
        """Put node in maintenance mode."""
        self.status = NodeStatus.MAINTENANCE

    def record_task(self, success: bool, reward: float = 0.0) -> None:
        """Record a completed task and reward."""
        self.resources.record_task_completion(success)
        if success:
            self.earned_tokens += reward

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_id": self.node_id,
            "name": self.name,
            "region": self.region,
            "status": self.status.value,
            "resources": self.resources.to_dict(),
            "reputation": self.reputation,
            "staked_tokens": self.staked_tokens,
            "earned_tokens": self.earned_tokens,
            "endpoint": self.endpoint,
            "capabilities": self.capabilities,
        }
