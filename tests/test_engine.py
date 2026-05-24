"""Tests for the compute engine."""

import pytest
from omnimesh.core.engine import ComputeEngine
from omnimesh.core.task import Task, TaskStatus, TaskPriority, TaskRequirements, TaskResult
from omnimesh.core.resources import ResourcePool, GPUResource, GPUArchitecture, CPUResource


def make_node(node_id="node-1", gpu_mem=24000, region="us-east-1"):
    """Helper to create a test node."""
    gpu = GPUResource(
        device_id="gpu-0", name="RTX 4090", architecture=GPUArchitecture.NVIDIA_ADA,
        memory_total_mb=gpu_mem, memory_free_mb=gpu_mem,
        compute_capability="8.9",
    )
    return ResourcePool(
        node_id=node_id, gpus=[gpu],
        cpu=CPUResource(cores=16, threads=32, frequency_ghz=3.5),
        ram_total_mb=32000, ram_free_mb=28000,
        region=region,
    )


def make_task(name="test-task", gpu_mem=8000, priority=TaskPriority.NORMAL):
    """Helper to create a test task."""
    return Task(
        name=name,
        model="test-model",
        input_data=b"test input",
        requirements=TaskRequirements(gpu_memory_mb=gpu_mem, gpu_count=1),
        priority=priority,
    )


class TestComputeEngine:
    def test_register_node(self):
        engine = ComputeEngine()
        node = make_node()
        engine.register_node(node)
        assert "node-1" in engine.nodes

    def test_submit_task(self):
        engine = ComputeEngine()
        task = make_task()
        task_id = engine.submit(task)
        assert task_id in engine.tasks

    def test_schedule_assigns_task(self):
        engine = ComputeEngine()
        engine.register_node(make_node())
        task = make_task()
        engine.submit(task)
        assignments = engine.schedule()
        assert len(assignments) == 1
        assert assignments[0][1] == "node-1"

    def test_execute_task(self):
        engine = ComputeEngine()
        engine.register_node(make_node())
        task = make_task()
        engine.submit(task)
        engine.schedule()
        result = engine.execute(task.task_id)
        assert result.success
        assert task.status == TaskStatus.COMPLETED

    def test_priority_scheduling(self):
        engine = ComputeEngine()
        engine.register_node(make_node())
        low = make_task(name="low", priority=TaskPriority.LOW)
        high = make_task(name="high", priority=TaskPriority.HIGH)
        engine.submit(low)
        engine.submit(high)
        assignments = engine.schedule()
        # High priority should be scheduled first
        assert assignments[0][0] == high.task_id

    def test_cancel_task(self):
        engine = ComputeEngine()
        task = make_task()
        engine.submit(task)
        assert engine.cancel_task(task.task_id)
        assert task.status == TaskStatus.CANCELLED

    def test_max_concurrent(self):
        engine = ComputeEngine(max_concurrent_tasks=1)
        engine.register_node(make_node())
        t1 = make_task(name="t1")
        t2 = make_task(name="t2")
        engine.submit(t1)
        engine.schedule()
        engine.execute(t1.task_id)
        engine.submit(t2)
        engine.schedule()
        engine.execute(t2.task_id)
        assert t2.status == TaskStatus.COMPLETED


class TestTask:
    def test_task_lifecycle(self):
        task = make_task()
        assert task.status == TaskStatus.PENDING
        task.assign("node-1")
        assert task.status == TaskStatus.ASSIGNED
        task.start()
        assert task.status == TaskStatus.RUNNING
        result = TaskResult(task_id=task.task_id, success=True)
        task.complete(result)
        assert task.status == TaskStatus.COMPLETED

    def test_task_retry(self):
        task = make_task()
        task.fail("error")
        assert task.retry()
        assert task.status == TaskStatus.RETRYING
        assert task.retry_count == 1


class TestResourcePool:
    def test_can_handle_task(self):
        node = make_node(gpu_mem=24000)
        assert node.can_handle_task(gpu_memory_mb=8000, gpu_count=1)

    def test_cannot_handle_oversized_task(self):
        node = make_node(gpu_mem=8000)
        assert not node.can_handle_task(gpu_memory_mb=16000, gpu_count=1)

    def test_reputation_tracking(self):
        node = make_node()
        node.record_task_completion(True)
        node.record_task_completion(True)
        node.record_task_completion(False)
        assert node.success_rate < 1.0
