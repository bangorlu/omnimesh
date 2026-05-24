"""Matchmaker — intelligent scheduling of tasks to compute nodes.

Uses multi-factor scoring to match tasks with optimal nodes based on
resource requirements, node reputation, cost, and latency.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import Enum
from typing import Any

from omnimesh.core.task import Task, TaskRequirements
from omnimesh.core.resources import ResourcePool

logger = logging.getLogger(__name__)


class SchedulePolicy(Enum):
    """Scheduling optimization policies."""
    COST_OPTIMAL = "cost_optimal"          # Minimize cost
    PERFORMANCE_OPTIMAL = "performance"    # Maximize speed
    BALANCED = "balanced"                  # Balance cost/speed
    REGION_AFFINITY = "region_affinity"    # Prefer specific region
    REPUTATION_FIRST = "reputation_first"  # Highest reputation nodes


@dataclass
class ScheduleDecision:
    """Result of a scheduling decision."""
    task_id: str
    node_id: str
    estimated_cost: float
    estimated_duration_s: float
    score: float
    reason: str


class Matchmaker:
    """Multi-factor task-to-node matchmaker.

    Scores candidate nodes based on resource fit, reputation,
    cost, latency, and regional preference to find optimal placement.

    Example:
        >>> mm = Matchmaker(policy=SchedulePolicy.BALANCED)
        >>> decision = mm.match(task, available_nodes)
        >>> print(decision.node_id, decision.score)
    """

    # Scoring weights for balanced policy
    WEIGHTS = {
        SchedulePolicy.COST_OPTIMAL: {
            "resource_fit": 0.2, "reputation": 0.1,
            "cost": 0.5, "latency": 0.1, "region": 0.1,
        },
        SchedulePolicy.PERFORMANCE_OPTIMAL: {
            "resource_fit": 0.3, "reputation": 0.2,
            "cost": 0.1, "latency": 0.3, "region": 0.1,
        },
        SchedulePolicy.BALANCED: {
            "resource_fit": 0.25, "reputation": 0.25,
            "cost": 0.2, "latency": 0.2, "region": 0.1,
        },
        SchedulePolicy.REGION_AFFINITY: {
            "resource_fit": 0.15, "reputation": 0.15,
            "cost": 0.15, "latency": 0.15, "region": 0.4,
        },
        SchedulePolicy.REPUTATION_FIRST: {
            "resource_fit": 0.15, "reputation": 0.5,
            "cost": 0.15, "latency": 0.1, "region": 0.1,
        },
    }

    def __init__(self, policy: SchedulePolicy = SchedulePolicy.BALANCED, preferred_region: str = ""):
        self.policy = policy
        self.preferred_region = preferred_region
        self.weights = self.WEIGHTS[policy]

    def match(
        self,
        task: Task,
        nodes: dict[str, ResourcePool],
        max_candidates: int = 10,
    ) -> ScheduleDecision | None:
        """Find the best node for a task.

        Args:
            task: Task to schedule.
            nodes: Available node resources.
            max_candidates: Max candidates to evaluate.

        Returns:
            ScheduleDecision with best match, or None if no suitable node.
        """
        candidates = []

        for node_id, node in nodes.items():
            # Quick eligibility check
            if not node.can_handle_task(
                gpu_memory_mb=task.requirements.gpu_memory_mb,
                gpu_count=task.requirements.gpu_count,
                cpu_cores=task.requirements.cpu_cores,
                ram_mb=task.requirements.ram_mb,
                requires_fp16=task.requirements.requires_fp16,
                requires_int8=task.requirements.requires_int8,
            ):
                continue

            score = self._score_node(task, node)
            candidates.append((node_id, node, score))

        if not candidates:
            return None

        # Sort by score (highest first)
        candidates.sort(key=lambda x: x[2], reverse=True)
        best_id, best_node, best_score = candidates[0]

        # Estimate cost and duration
        est_cost = self._estimate_cost(task, best_node)
        est_duration = self._estimate_duration(task, best_node)

        return ScheduleDecision(
            task_id=task.task_id,
            node_id=best_id,
            estimated_cost=est_cost,
            estimated_duration_s=est_duration,
            score=best_score,
            reason=f"Best match: {best_score:.2f} score, {best_node.reputation_score:.0f} rep",
        )

    def _score_node(self, task: Task, node: ResourcePool) -> float:
        """Calculate composite score for a node-task pair."""
        w = self.weights

        # Resource fit (how well resources match requirements)
        resource_score = self._resource_fit_score(task.requirements, node)

        # Reputation
        rep_score = node.reputation_score / 100.0

        # Cost (inverse — lower cost = higher score)
        cost_score = self._cost_score(task, node)

        # Latency (inverse — lower latency = higher score)
        latency_score = max(0, 1.0 - (node.network.latency_ms / 200.0))

        # Region preference
        region_score = 1.0 if node.region == self.preferred_region else 0.5

        total = (
            w["resource_fit"] * resource_score
            + w["reputation"] * rep_score
            + w["cost"] * cost_score
            + w["latency"] * latency_score
            + w["region"] * region_score
        )

        return total

    def _resource_fit_score(self, req: TaskRequirements, node: ResourcePool) -> float:
        """Score how well node resources match task requirements."""
        score = 0.0
        checks = 0

        # GPU memory fit
        if req.gpu_memory_mb > 0:
            free = node.free_gpu_memory_mb
            ratio = min(free / max(req.gpu_memory_mb, 1), 2.0) / 2.0
            score += ratio
            checks += 1

        # CPU fit
        if req.cpu_cores > 0:
            ratio = min(node.cpu.cores / max(req.cpu_cores, 1), 2.0) / 2.0
            score += ratio
            checks += 1

        # RAM fit
        if req.ram_mb > 0:
            ratio = min(node.ram_free_mb / max(req.ram_mb, 1), 2.0) / 2.0
            score += ratio
            checks += 1

        return score / max(checks, 1)

    def _cost_score(self, task: Task, node: ResourcePool) -> float:
        """Estimate cost score (simplified)."""
        # Higher reputation = slightly higher cost
        base_cost = 0.01 * task.requirements.gpu_count
        rep_factor = node.reputation_score / 100.0
        return max(0, 1.0 - (base_cost * rep_factor))

    def _estimate_cost(self, task: Task, node: ResourcePool) -> float:
        """Estimate task execution cost in tokens."""
        base = 0.001 * task.requirements.gpu_memory_mb
        duration_factor = task.requirements.max_duration_seconds / 3600
        return base * duration_factor * (node.reputation_score / 100.0)

    def _estimate_duration(self, task: Task, node: ResourcePool) -> float:
        """Estimate task execution duration in seconds."""
        # Simple heuristic based on input size and resources
        base_time = len(task.input_data) / (1024 * 1024)  # seconds per MB
        gpu_factor = 1.0 / max(node.gpu_count, 1)
        return max(1.0, base_time * gpu_factor)
