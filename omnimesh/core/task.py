"""Compute task definition and lifecycle management.

Tasks are the fundamental unit of work in OmniMesh. Each task represents
a computation (inference, training, data processing) that can be distributed
across the network.
"""

from __future__ import annotations

import hashlib
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable


class TaskStatus(Enum):
    """Task lifecycle states."""
    PENDING = "pending"          # Queued, waiting for resources
    ASSIGNED = "assigned"        # Assigned to a node
    RUNNING = "running"          # Currently executing
    COMPLETED = "completed"      # Successfully finished
    FAILED = "failed"            # Execution failed
    CANCELLED = "cancelled"      # Cancelled by user
    TIMEOUT = "timeout"          # Exceeded time limit
    RETRYING = "retrying"        # Being retried on different node


class TaskPriority(Enum):
    """Task priority levels."""
    LOW = 0
    NORMAL = 1
    HIGH = 2
    CRITICAL = 3


@dataclass
class TaskRequirements:
    """Resource requirements for a task."""
    gpu_memory_mb: int = 0          # Required GPU memory (MB)
    gpu_count: int = 0              # Number of GPUs needed
    cpu_cores: int = 1              # CPU cores needed
    ram_mb: int = 512               # RAM needed (MB)
    disk_mb: int = 1024             # Disk space needed (MB)
    max_duration_seconds: int = 3600  # Max execution time
    min_bandwidth_mbps: float = 10.0  # Minimum network bandwidth
    gpu_architectures: list[str] = field(default_factory=lambda: ["any"])
    requires_fp16: bool = False     # Needs FP16 support
    requires_int8: bool = False     # Needs INT8 quantization support


@dataclass
class TaskResult:
    """Result of a completed task."""
    task_id: str
    success: bool
    output_data: bytes = b""
    output_url: str = ""
    metrics: dict[str, Any] = field(default_factory=dict)
    error_message: str = ""
    execution_time_seconds: float = 0.0
    node_id: str = ""
    gpu_utilization: float = 0.0
    tokens_processed: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "success": self.success,
            "output_url": self.output_url,
            "metrics": self.metrics,
            "error_message": self.error_message,
            "execution_time_seconds": self.execution_time_seconds,
            "node_id": self.node_id,
            "gpu_utilization": self.gpu_utilization,
            "tokens_processed": self.tokens_processed,
        }


@dataclass
class Task:
    """A compute task in the OmniMesh network.

    Example:
        >>> task = Task(
        ...     name="llama-inference",
        ...     model="meta-llama/Llama-3-8B",
        ...     input_data=b'{"prompt": "Hello world"}',
        ...     requirements=TaskRequirements(gpu_memory_mb=16000, gpu_count=1),
        ... )
        >>> task.status
        TaskStatus.PENDING
    """
    name: str
    model: str = ""
    input_data: bytes = b""
    input_url: str = ""
    requirements: TaskRequirements = field(default_factory=TaskRequirements)
    priority: TaskPriority = TaskPriority.NORMAL
    task_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    status: TaskStatus = TaskStatus.PENDING
    created_at: float = field(default_factory=time.time)
    assigned_at: float = 0.0
    started_at: float = 0.0
    completed_at: float = 0.0
    assigned_node: str = ""
    owner: str = ""
    retry_count: int = 0
    max_retries: int = 3
    timeout_seconds: int = 3600
    metadata: dict[str, Any] = field(default_factory=dict)
    result: TaskResult | None = None
    checkpoint_url: str = ""

    def __post_init__(self):
        if not self.timeout_seconds:
            self.timeout_seconds = self.requirements.max_duration_seconds

    @property
    def is_terminal(self) -> bool:
        """Check if task is in a final state."""
        return self.status in (
            TaskStatus.COMPLETED,
            TaskStatus.FAILED,
            TaskStatus.CANCELLED,
            TaskStatus.TIMEOUT,
        )

    @property
    def elapsed_seconds(self) -> float:
        """Get elapsed time since task started."""
        if not self.started_at:
            return 0.0
        end = self.completed_at or time.time()
        return end - self.started_at

    @property
    def queue_time_seconds(self) -> float:
        """Get time spent in queue before execution."""
        if not self.assigned_at:
            return time.time() - self.created_at
        return self.assigned_at - self.created_at

    def assign(self, node_id: str) -> None:
        """Assign task to a compute node."""
        self.assigned_node = node_id
        self.assigned_at = time.time()
        self.status = TaskStatus.ASSIGNED

    def start(self) -> None:
        """Mark task as running."""
        self.started_at = time.time()
        self.status = TaskStatus.RUNNING

    def complete(self, result: TaskResult) -> None:
        """Mark task as completed."""
        self.completed_at = time.time()
        self.result = result
        self.status = TaskStatus.COMPLETED if result.success else TaskStatus.FAILED

    def fail(self, error: str) -> None:
        """Mark task as failed."""
        self.completed_at = time.time()
        self.result = TaskResult(task_id=self.task_id, success=False, error_message=error)
        self.status = TaskStatus.FAILED

    def cancel(self) -> None:
        """Cancel the task."""
        self.completed_at = time.time()
        self.status = TaskStatus.CANCELLED

    def retry(self) -> bool:
        """Attempt to retry the task."""
        if self.retry_count >= self.max_retries:
            return False
        self.retry_count += 1
        self.status = TaskStatus.RETRYING
        self.assigned_node = ""
        self.assigned_at = 0.0
        self.started_at = 0.0
        return True

    def hash(self) -> str:
        """Generate deterministic hash for task verification."""
        data = f"{self.task_id}:{self.model}:{self.input_data.hex()}"
        return hashlib.sha256(data.encode()).hexdigest()

    def to_dict(self) -> dict[str, Any]:
        """Serialize task to dictionary."""
        return {
            "task_id": self.task_id,
            "name": self.name,
            "model": self.model,
            "status": self.status.value,
            "priority": self.priority.value,
            "assigned_node": self.assigned_node,
            "owner": self.owner,
            "created_at": self.created_at,
            "elapsed_seconds": self.elapsed_seconds,
            "queue_time_seconds": self.queue_time_seconds,
            "retry_count": self.retry_count,
            "result": self.result.to_dict() if self.result else None,
            "requirements": {
                "gpu_memory_mb": self.requirements.gpu_memory_mb,
                "gpu_count": self.requirements.gpu_count,
                "cpu_cores": self.requirements.cpu_cores,
                "ram_mb": self.requirements.ram_mb,
            },
        }
