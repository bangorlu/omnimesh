"""Tests for the scheduler matchmaker."""

import pytest
from omnimesh.scheduler.matchmaker import Matchmaker, SchedulePolicy
from omnimesh.core.task import Task, TaskRequirements, TaskPriority
from omnimesh.core.resources import ResourcePool, GPUResource, GPUArchitecture, CPUResource, NetworkResource


def make_node(node_id, gpu_mem=24000, region="us-east-1", rep=100.0, latency=10.0):
    gpu = GPUResource(device_id="g0", name="RTX4090", architecture=GPUArchitecture.NVIDIA_ADA,
                      memory_total_mb=gpu_mem, memory_free_mb=gpu_mem, compute_capability="8.9")
    return ResourcePool(
        node_id=node_id, gpus=[gpu],
        cpu=CPUResource(cores=16, threads=32, frequency_ghz=3.5),
        ram_total_mb=32000, ram_free_mb=28000,
        network=NetworkResource(bandwidth_mbps=1000, latency_ms=latency),
        region=region, reputation_score=rep,
    )


def make_task(gpu_mem=8000):
    return Task(name="test", model="llama", requirements=TaskRequirements(gpu_memory_mb=gpu_mem))


class TestMatchmaker:
    def test_basic_match(self):
        mm = Matchmaker()
        nodes = {"n1": make_node("n1")}
        task = make_task()
        decision = mm.match(task, nodes)
        assert decision is not None
        assert decision.node_id == "n1"

    def test_prefers_higher_reputation(self):
        mm = Matchmaker(policy=SchedulePolicy.REPUTATION_FIRST)
        nodes = {
            "n1": make_node("n1", rep=60),
            "n2": make_node("n2", rep=95),
        }
        decision = mm.match(make_task(), nodes)
        assert decision.node_id == "n2"

    def test_no_suitable_node(self):
        mm = Matchmaker()
        nodes = {"n1": make_node("n1", gpu_mem=4000)}
        decision = mm.match(make_task(gpu_mem=16000), nodes)
        assert decision is None

    def test_region_affinity(self):
        mm = Matchmaker(policy=SchedulePolicy.REGION_AFFINITY, preferred_region="eu-west-1")
        nodes = {
            "n1": make_node("n1", region="us-east-1"),
            "n2": make_node("n2", region="eu-west-1"),
        }
        decision = mm.match(make_task(), nodes)
        assert decision.node_id == "n2"
