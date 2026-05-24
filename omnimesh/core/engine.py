"""Main compute engine — orchestrates task scheduling and execution."""

from __future__ import annotations

import logging
import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Callable

from omnimesh.core.task import Task, TaskStatus, TaskPriority, TaskResult
from omnimesh.core.resources import ResourcePool

logger = logging.getLogger(__name__)


@dataclass
class EngineStats:
    """Aggregate engine statistics."""
    total_tasks: int = 0
    completed_tasks: int = 0
    failed_tasks: int = 0
    active_tasks: int = 0
    total_nodes: int = 0
    online_nodes: int = 0
    total_gpu_memory_gb: float = 0.0
    free_gpu_memory_gb: float = 0.0
    avg_queue_time_s: float = 0.0
    avg_execution_time_s: float = 0.0
    throughput_tasks_per_hour: float = 0.0


class ComputeEngine:
    """Central compute engine for OmniMesh network.

    Manages task submission, scheduling, execution, and result collection.
    Coordinates with compute nodes and the marketplace for resource allocation.

    Example:
        >>> engine = ComputeEngine()
        >>> engine.register_node(node)
        >>> task = Task(name="inference", model="llama-3-8b", ...)
        >>> task_id = engine.submit(task)
        >>> result = engine.wait_for_result(task_id)
    """

    def __init__(self, max_concurrent_tasks: int = 1000):
        self.nodes: dict[str, ResourcePool] = {}
        self.tasks: dict[str, Task] = {}
        self.max_concurrent = max_concurrent_tasks
        self._task_queue: list[str] = []  # Pending task IDs
        self._callbacks: dict[str, list[Callable]] = defaultdict(list)
        self._start_time = time.time()
        self._completed_count = 0
        self._total_queue_time = 0.0
        self._total_exec_time = 0.0

    def register_node(self, node: ResourcePool) -> None:
        """Register a compute node with the engine."""
        self.nodes[node.node_id] = node
        logger.info("Node %s registered (%d GPUs, %d MB RAM)",
                     node.node_id, node.gpu_count, node.ram_total_mb)

    def unregister_node(self, node_id: str) -> None:
        """Remove a node from the network."""
        if node_id in self.nodes:
            del self.nodes[node_id]
            logger.info("Node %s unregistered", node_id)

    def submit(self, task: Task) -> str:
        """Submit a task for execution.

        Args:
            task: The compute task to execute.

        Returns:
            The task ID for tracking.

        Raises:
            RuntimeError: If max concurrent tasks exceeded.
        """
        active = sum(1 for t in self.tasks.values()
                     if t.status in (TaskStatus.RUNNING, TaskStatus.ASSIGNED))
        if active >= self.max_concurrent:
            raise RuntimeError(f"Max concurrent tasks ({self.max_concurrent}) reached")

        self.tasks[task.task_id] = task
        self._task_queue.append(task.task_id)
        logger.info("Task %s submitted: %s (priority: %s)",
                     task.task_id, task.name, task.priority.name)
        return task.task_id

    def schedule(self) -> list[tuple[str, str]]:
        """Schedule pending tasks to available nodes.

        Returns:
            List of (task_id, node_id) assignments.
        """
        assignments = []

        # Sort queue by priority (highest first)
        self._task_queue.sort(
            key=lambda tid: self.tasks[tid].priority.value,
            reverse=True,
        )

        for task_id in list(self._task_queue):
            task = self.tasks[task_id]
            if task.status != TaskStatus.PENDING:
                self._task_queue.remove(task_id)
                continue

            # Find best matching node
            node_id = self._find_best_node(task)
            if not node_id:
                continue

            # Assign task
            node = self.nodes[node_id]
            task.assign(node_id)
            self._task_queue.remove(task_id)
            assignments.append((task_id, node_id))

            logger.info("Task %s → Node %s", task_id, node_id)

        return assignments

    def execute(self, task_id: str) -> TaskResult:
        """Execute a task (simulate — in production, sends to node).

        Args:
            task_id: Task to execute.

        Returns:
            TaskResult with execution output.
        """
        task = self.tasks.get(task_id)
        if not task:
            raise ValueError(f"Task {task_id} not found")

        task.start()

        # Simulate execution
        import hashlib
        output = hashlib.sha256(task.input_data + task.model.encode()).digest()

        result = TaskResult(
            task_id=task_id,
            success=True,
            output_data=output,
            output_url=f"https://storage.omnimesh.io/results/{task_id}",
            metrics={"gpu_memory_peak_mb": task.requirements.gpu_memory_mb * 0.8},
            execution_time_seconds=2.5,
            node_id=task.assigned_node,
            gpu_utilization=87.3,
            tokens_processed=len(task.input_data) * 4,
        )

        task.complete(result)

        # Update stats
        self._completed_count += 1
        self._total_queue_time += task.queue_time_seconds
        self._total_exec_time += task.elapsed_seconds

        # Update node reputation
        if task.assigned_node in self.nodes:
            self.nodes[task.assigned_node].record_task_completion(True)

        # Trigger callbacks
        for cb in self._callbacks.get("complete", []):
            cb(task, result)

        return result

    def wait_for_result(self, task_id: str, timeout: float = 300) -> TaskResult:
        """Wait for a task to complete (blocking).

        Args:
            task_id: Task to wait for.
            timeout: Maximum wait time in seconds.

        Returns:
            TaskResult when task completes.

        Raises:
            TimeoutError: If task doesn't complete within timeout.
        """
        start = time.time()
        while time.time() - start < timeout:
            task = self.tasks.get(task_id)
            if task and task.is_terminal:
                if task.result:
                    return task.result
                raise RuntimeError(f"Task {task_id} ended without result: {task.status}")
            time.sleep(0.1)
        raise TimeoutError(f"Task {task_id} timed out after {timeout}s")

    def cancel_task(self, task_id: str) -> bool:
        """Cancel a pending or running task."""
        task = self.tasks.get(task_id)
        if not task or task.is_terminal:
            return False
        task.cancel()
        if task_id in self._task_queue:
            self._task_queue.remove(task_id)
        return True

    def get_task(self, task_id: str) -> Task | None:
        """Get task by ID."""
        return self.tasks.get(task_id)

    def get_stats(self) -> EngineStats:
        """Get aggregate engine statistics."""
        active = sum(1 for t in self.tasks.values()
                     if t.status in (TaskStatus.RUNNING, TaskStatus.ASSIGNED))
        online = sum(1 for n in self.nodes.values() if n.is_healthy)

        elapsed = time.time() - self._start_time
        throughput = (self._completed_count / elapsed * 3600) if elapsed > 0 else 0

        return EngineStats(
            total_tasks=len(self.tasks),
            completed_tasks=self._completed_count,
            failed_tasks=sum(1 for t in self.tasks.values() if t.status == TaskStatus.FAILED),
            active_tasks=active,
            total_nodes=len(self.nodes),
            online_nodes=online,
            total_gpu_memory_gb=sum(n.total_gpu_memory_mb for n in self.nodes.values()) / 1024,
            free_gpu_memory_gb=sum(n.free_gpu_memory_mb for n in self.nodes.values()) / 1024,
            avg_queue_time_s=(self._total_queue_time / self._completed_count) if self._completed_count else 0,
            avg_execution_time_s=(self._total_exec_time / self._completed_count) if self._completed_count else 0,
            throughput_tasks_per_hour=throughput,
        )

    def on(self, event: str, callback: Callable) -> None:
        """Register an event callback."""
        self._callbacks[event].append(callback)

    def _find_best_node(self, task: Task) -> str | None:
        """Find the best node for a task based on requirements and reputation."""
        candidates = []
        for node_id, node in self.nodes.items():
            if node.can_handle_task(
                gpu_memory_mb=task.requirements.gpu_memory_mb,
                gpu_count=task.requirements.gpu_count,
                cpu_cores=task.requirements.cpu_cores,
                ram_mb=task.requirements.ram_mb,
                requires_fp16=task.requirements.requires_fp16,
                requires_int8=task.requirements.requires_int8,
            ):
                # Score: reputation + free resources - latency
                score = (
                    node.reputation_score * 0.4
                    + (node.free_gpu_memory_mb / max(node.total_gpu_memory_mb, 1)) * 30
                    + (node.ram_free_mb / max(node.ram_total_mb, 1)) * 20
                    + (1 / max(node.network.latency_ms, 1)) * 10
                )
                candidates.append((node_id, score))

        if not candidates:
            return None

        # Return highest scored node
        candidates.sort(key=lambda x: x[1], reverse=True)
        return candidates[0][0]
