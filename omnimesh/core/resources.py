"""Resource pool management for compute nodes.

Tracks available GPU, CPU, memory, and bandwidth resources across
the OmniMesh network for intelligent task scheduling.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class GPUArchitecture(Enum):
    """Supported GPU architectures."""
    NVIDIA_AMPERE = "ampere"       # A100, A6000
    NVIDIA_HOPPER = "hopper"       # H100, H200
    NVIDIA_BLACKWELL = "blackwell" # B100, B200
    NVIDIA_ADA = "ada"             # RTX 4090, L40
    AMD_RDNA3 = "rdna3"           # RX 7900 XTX
    AMD_CDNA3 = "cdna3"           # MI300X
    APPLE_M4 = "m4"               # M4 Pro/Max
    ANY = "any"


@dataclass
class GPUResource:
    """A single GPU resource in the network."""
    device_id: str
    name: str                         # e.g., "NVIDIA H100 80GB"
    architecture: GPUArchitecture
    memory_total_mb: int              # Total VRAM in MB
    memory_free_mb: int               # Free VRAM in MB
    compute_capability: str           # e.g., "9.0"
    clock_mhz: int = 0
    temperature_c: float = 0.0
    utilization_pct: float = 0.0      # Current GPU utilization
    power_watts: float = 0.0
    supports_fp16: bool = True
    supports_int8: bool = True
    supports_bf16: bool = True

    @property
    def memory_usage_pct(self) -> float:
        """Memory usage percentage."""
        if self.memory_total_mb == 0:
            return 0.0
        return ((self.memory_total_mb - self.memory_free_mb) / self.memory_total_mb) * 100

    @property
    def is_available(self) -> bool:
        """Check if GPU has enough free memory for basic tasks."""
        return self.memory_free_mb > 1024 and self.utilization_pct < 95

    def can_handle(self, memory_mb: int, requires_fp16: bool = False, requires_int8: bool = False) -> bool:
        """Check if GPU can handle specific requirements."""
        if self.memory_free_mb < memory_mb:
            return False
        if requires_fp16 and not self.supports_fp16:
            return False
        if requires_int8 and not self.supports_int8:
            return False
        return True

    def to_dict(self) -> dict[str, Any]:
        return {
            "device_id": self.device_id,
            "name": self.name,
            "architecture": self.architecture.value,
            "memory_total_mb": self.memory_total_mb,
            "memory_free_mb": self.memory_free_mb,
            "utilization_pct": self.utilization_pct,
            "temperature_c": self.temperature_c,
            "is_available": self.is_available,
        }


@dataclass
class CPUResource:
    """CPU resource specification."""
    cores: int
    threads: int
    frequency_ghz: float
    architecture: str = "x86_64"
    utilization_pct: float = 0.0

    @property
    def is_available(self) -> bool:
        return self.utilization_pct < 90

    def to_dict(self) -> dict[str, Any]:
        return {
            "cores": self.cores,
            "threads": self.threads,
            "frequency_ghz": self.frequency_ghz,
            "architecture": self.architecture,
            "utilization_pct": self.utilization_pct,
        }


@dataclass
class NetworkResource:
    """Network bandwidth specification."""
    bandwidth_mbps: float
    latency_ms: float = 0.0
    region: str = "unknown"

    def to_dict(self) -> dict[str, Any]:
        return {
            "bandwidth_mbps": self.bandwidth_mbps,
            "latency_ms": self.latency_ms,
            "region": self.region,
        }


@dataclass
class ResourcePool:
    """Aggregated resources from a compute node.

    Represents the total compute capacity of a single node in the
    OmniMesh network, including GPUs, CPU, memory, and network.
    """
    node_id: str
    gpus: list[GPUResource] = field(default_factory=list)
    cpu: CPUResource = field(default_factory=lambda: CPUResource(cores=1, threads=2, frequency_ghz=2.0))
    ram_total_mb: int = 8192
    ram_free_mb: int = 4096
    disk_total_mb: int = 100000
    disk_free_mb: int = 50000
    network: NetworkResource = field(default_factory=lambda: NetworkResource(bandwidth_mbps=100.0))
    region: str = "us-east-1"
    last_heartbeat: float = field(default_factory=time.time)
    is_online: bool = True
    reputation_score: float = 100.0
    total_tasks_completed: int = 0
    total_tasks_failed: int = 0

    @property
    def total_gpu_memory_mb(self) -> int:
        """Total GPU memory across all devices."""
        return sum(g.memory_total_mb for g in self.gpus)

    @property
    def free_gpu_memory_mb(self) -> int:
        """Free GPU memory across all devices."""
        return sum(g.memory_free_mb for g in self.gpus)

    @property
    def gpu_count(self) -> int:
        """Number of GPU devices."""
        return len(self.gpus)

    @property
    def success_rate(self) -> float:
        """Task success rate."""
        total = self.total_tasks_completed + self.total_tasks_failed
        if total == 0:
            return 1.0
        return self.total_tasks_completed / total

    @property
    def is_healthy(self) -> bool:
        """Check if node is healthy and responsive."""
        if not self.is_online:
            return False
        heartbeat_age = time.time() - self.last_heartbeat
        return heartbeat_age < 60  # Must have heartbeat within 60s

    def can_handle_task(
        self,
        gpu_memory_mb: int = 0,
        gpu_count: int = 0,
        cpu_cores: int = 1,
        ram_mb: int = 512,
        requires_fp16: bool = False,
        requires_int8: bool = False,
    ) -> bool:
        """Check if this node can handle a task's requirements."""
        if not self.is_healthy:
            return False

        # Check GPU requirements
        if gpu_count > 0:
            available_gpus = [g for g in self.gpus if g.is_available]
            if len(available_gpus) < gpu_count:
                return False
            # Check memory on each GPU
            suitable_gpus = [
                g for g in available_gpus
                if g.can_handle(gpu_memory_mb, requires_fp16, requires_int8)
            ]
            if len(suitable_gpus) < gpu_count:
                return False

        # Check CPU
        if self.cpu.cores < cpu_cores:
            return False

        # Check RAM
        if self.ram_free_mb < ram_mb:
            return False

        return True

    def record_heartbeat(self) -> None:
        """Update heartbeat timestamp."""
        self.last_heartbeat = time.time()
        self.is_online = True

    def record_task_completion(self, success: bool) -> None:
        """Record a task completion for reputation tracking."""
        if success:
            self.total_tasks_completed += 1
        else:
            self.total_tasks_failed += 1
        # Update reputation score
        self.reputation_score = max(0, min(100, self.success_rate * 100))

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_id": self.node_id,
            "region": self.region,
            "gpus": [g.to_dict() for g in self.gpus],
            "cpu": self.cpu.to_dict(),
            "ram_total_mb": self.ram_total_mb,
            "ram_free_mb": self.ram_free_mb,
            "disk_free_mb": self.disk_free_mb,
            "network": self.network.to_dict(),
            "is_online": self.is_online,
            "is_healthy": self.is_healthy,
            "reputation_score": self.reputation_score,
            "success_rate": self.success_rate,
            "total_tasks_completed": self.total_tasks_completed,
            "total_gpu_memory_mb": self.total_gpu_memory_mb,
        }
