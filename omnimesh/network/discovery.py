"""Node discovery — DHT-based peer discovery for the OmniMesh network."""

from __future__ import annotations

import hashlib
import logging
import time
from dataclasses import dataclass, field
from typing import Any

from omnimesh.network.node import MeshNode, NodeStatus

logger = logging.getLogger(__name__)


@dataclass
class DiscoveryEntry:
    """A discovered node entry in the DHT."""
    node_id: str
    endpoint: str
    region: str
    last_seen: float
    reputation: float = 0.0
    capabilities: list[str] = field(default_factory=list)


class NodeDiscovery:
    """DHT-based node discovery for the OmniMesh network.

    Implements a simplified Kademlia DHT for peer discovery,
    allowing nodes to find each other and advertise capabilities.

    Example:
        >>> discovery = NodeDiscovery()
        >>> discovery.register(my_node)
        >>> nearby = discovery.find_nearby("us-east-1", gpu_required=True)
    """

    def __init__(self, k_bucket_size: int = 20):
        self.k = k_bucket_size
        self._entries: dict[str, DiscoveryEntry] = {}
        self._buckets: dict[int, list[str]] = {}  # distance -> node_ids
        self._region_index: dict[str, list[str]] = {}

    def register(self, node: MeshNode) -> None:
        """Register a node in the discovery network."""
        entry = DiscoveryEntry(
            node_id=node.node_id,
            endpoint=node.endpoint,
            region=node.region,
            last_seen=time.time(),
            reputation=node.reputation,
            capabilities=node.capabilities,
        )
        self._entries[node.node_id] = entry

        # Update region index
        if node.region not in self._region_index:
            self._region_index[node.region] = []
        if node.node_id not in self._region_index[node.region]:
            self._region_index[node.region].append(node.node_id)

        # Update DHT bucket
        distance = self._distance(node.node_id)
        if distance not in self._buckets:
            self._buckets[distance] = []
        if node.node_id not in self._buckets[distance]:
            self._buckets[distance].append(node.node_id)

        logger.info("Node %s discovered in region %s", node.node_id[:8], node.region)

    def unregister(self, node_id: str) -> None:
        """Remove a node from discovery."""
        if node_id in self._entries:
            entry = self._entries.pop(node_id)
            if entry.region in self._region_index:
                self._region_index[entry.region] = [
                    nid for nid in self._region_index[entry.region] if nid != node_id
                ]

    def find_nearby(
        self,
        region: str | None = None,
        gpu_required: bool = False,
        min_reputation: float = 0.0,
        limit: int = 10,
    ) -> list[DiscoveryEntry]:
        """Find nearby nodes matching criteria.

        Args:
            region: Preferred region (optional).
            gpu_required: Whether GPU is required.
            min_reputation: Minimum reputation score.
            limit: Maximum results.

        Returns:
            List of matching discovery entries.
        """
        candidates = list(self._entries.values())

        # Filter by region if specified
        if region and region in self._region_index:
            region_ids = set(self._region_index[region])
            candidates = [e for e in candidates if e.node_id in region_ids]

        # Filter by capabilities
        if gpu_required:
            candidates = [e for e in candidates if "gpu" in e.capabilities]

        # Filter by reputation
        candidates = [e for e in candidates if e.reputation >= min_reputation]

        # Sort by reputation (highest first)
        candidates.sort(key=lambda e: e.reputation, reverse=True)

        return candidates[:limit]

    def find_by_id(self, node_id: str) -> DiscoveryEntry | None:
        """Find a specific node by ID."""
        return self._entries.get(node_id)

    def get_all(self) -> list[DiscoveryEntry]:
        """Get all discovered nodes."""
        return list(self._entries.values())

    def cleanup(self, max_age_seconds: float = 300) -> int:
        """Remove stale entries.

        Args:
            max_age_seconds: Maximum age before entry is considered stale.

        Returns:
            Number of entries removed.
        """
        now = time.time()
        stale = [
            nid for nid, entry in self._entries.items()
            if now - entry.last_seen > max_age_seconds
        ]
        for nid in stale:
            self.unregister(nid)
        return len(stale)

    def _distance(self, node_id: str) -> int:
        """Calculate XOR distance bucket (simplified Kademlia)."""
        h = hashlib.sha256(node_id.encode()).digest()
        # Use first byte as distance bucket (0-255)
        return h[0]
