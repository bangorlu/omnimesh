"""Bidding system — auction-based resource allocation."""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Bid:
    """A bid for compute resources."""
    bid_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    node_id: str = ""
    task_id: str = ""
    price_per_hour: float = 0.0
    max_hours: float = 1.0
    gpu_count: int = 1
    gpu_type: str = "default"
    region: str = ""
    reputation_score: float = 0.0
    timestamp: float = field(default_factory=time.time)
    accepted: bool = False

    @property
    def total_bid(self) -> float:
        return self.price_per_hour * self.max_hours * self.gpu_count

    def to_dict(self) -> dict[str, Any]:
        return {
            "bid_id": self.bid_id,
            "node_id": self.node_id,
            "price_per_hour": self.price_per_hour,
            "total_bid": self.total_bid,
            "gpu_count": self.gpu_count,
            "reputation_score": self.reputation_score,
        }


@dataclass
class BidAuction:
    """Reverse auction for compute resources.

    Node operators bid on tasks, and the best bid wins.
    Scoring considers price, reputation, and resource quality.

    Example:
        >>> auction = BidAuction(task_id="task-1", max_budget=10.0)
        >>> auction.add_bid(Bid(node_id="node-1", price_per_hour=0.5, ...))
        >>> winner = auction.close()
    """
    task_id: str
    max_budget: float = 100.0
    min_reputation: float = 50.0
    duration_seconds: float = 60.0
    created_at: float = field(default_factory=time.time)
    bids: list[Bid] = field(default_factory=list)
    closed: bool = False
    winner: Bid | None = None

    @property
    def is_expired(self) -> bool:
        return time.time() - self.created_at > self.duration_seconds

    @property
    def bid_count(self) -> int:
        return len(self.bids)

    def add_bid(self, bid: Bid) -> bool:
        """Add a bid to the auction.

        Returns:
            True if bid was accepted, False if rejected.
        """
        if self.closed or self.is_expired:
            return False
        if bid.reputation_score < self.min_reputation:
            return False
        if bid.total_bid > self.max_budget:
            return False
        self.bids.append(bid)
        return True

    def close(self) -> Bid | None:
        """Close the auction and select the winner.

        Winner is selected based on weighted score:
        - 60% price (lower is better)
        - 40% reputation (higher is better)

        Returns:
            Winning Bid, or None if no valid bids.
        """
        self.closed = True

        if not self.bids:
            return None

        best_score = -1.0
        best_bid = None

        for bid in self.bids:
            # Normalize price (lower = better)
            max_price = max(b.price_per_hour for b in self.bids)
            price_score = 1.0 - (bid.price_per_hour / max(max_price, 0.01))

            # Normalize reputation (higher = better)
            rep_score = bid.reputation_score / 100.0

            # Weighted score
            score = 0.6 * price_score + 0.4 * rep_score

            if score > best_score:
                best_score = score
                best_bid = bid

        if best_bid:
            best_bid.accepted = True
            self.winner = best_bid

        return best_bid

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "max_budget": self.max_budget,
            "bid_count": self.bid_count,
            "closed": self.closed,
            "winner": self.winner.to_dict() if self.winner else None,
        }
