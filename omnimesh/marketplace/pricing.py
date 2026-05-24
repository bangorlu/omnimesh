"""Dynamic pricing engine for compute resources."""

from __future__ import annotations

import time
from dataclasses import dataclass
from enum import Enum
from typing import Any


class PriceModel(Enum):
    """Pricing models for compute resources."""
    FIXED = "fixed"              # Fixed price per unit
    SPOT = "spot"                # Market-based spot pricing
    ON_DEMAND = "on_demand"      # Pay per use
    RESERVED = "reserved"        # Pre-paid reservation


@dataclass
class PriceQuote:
    """A price quote for compute resources."""
    model: PriceModel
    price_per_gpu_hour: float      # OMNI tokens per GPU-hour
    price_per_cpu_hour: float      # OMNI tokens per CPU-hour
    price_per_gb_ram_hour: float   # OMNI tokens per GB RAM-hour
    price_per_gb_storage: float    # OMNI tokens per GB storage
    total_estimated: float         # Total estimated cost
    valid_until: float             # Quote expiration
    region: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "model": self.model.value,
            "price_per_gpu_hour": self.price_per_gpu_hour,
            "price_per_cpu_hour": self.price_per_cpu_hour,
            "total_estimated": self.total_estimated,
            "valid_until": self.valid_until,
            "region": self.region,
        }


class PricingEngine:
    """Dynamic pricing engine for the OmniMesh marketplace.

    Calculates fair prices based on supply/demand, node reputation,
    resource type, and market conditions.

    Example:
        >>> engine = PricingEngine()
        >>> quote = engine.get_quote(
        ...     gpu_hours=2, gpu_type="H100", region="us-east-1"
        ... )
    """

    # Base prices in OMNI tokens
    BASE_GPU_PRICES = {
        "H100": 2.5,
        "H200": 3.0,
        "A100": 1.5,
        "A6000": 1.0,
        "RTX4090": 0.8,
        "MI300X": 2.0,
        "default": 1.0,
    }

    REGION_MULTIPLIERS = {
        "us-east-1": 1.0,
        "us-west-2": 1.05,
        "eu-west-1": 1.1,
        "ap-southeast-1": 1.15,
        "default": 1.0,
    }

    def __init__(self):
        self._demand_factor: float = 1.0
        self._supply_factor: float = 1.0
        self._price_history: list[tuple[float, float]] = []

    def get_quote(
        self,
        gpu_hours: float = 0,
        gpu_type: str = "default",
        cpu_hours: float = 0,
        ram_gb_hours: float = 0,
        storage_gb: float = 0,
        region: str = "us-east-1",
        model: PriceModel = PriceModel.ON_DEMAND,
        reputation_discount: float = 0.0,
    ) -> PriceQuote:
        """Get a price quote for compute resources.

        Args:
            gpu_hours: Number of GPU-hours needed.
            gpu_type: Type of GPU (H100, A100, etc.).
            cpu_hours: Number of CPU-hours.
            ram_gb_hours: GB-hours of RAM.
            storage_gb: GB of storage.
            region: Deployment region.
            model: Pricing model.
            reputation_discount: Discount based on user reputation (0-0.2).

        Returns:
            PriceQuote with detailed pricing.
        """
        # Base prices
        gpu_base = self.BASE_GPU_PRICES.get(gpu_type, self.BASE_GPU_PRICES["default"])
        cpu_base = 0.05
        ram_base = 0.01
        storage_base = 0.001

        # Apply market factors
        market_factor = self._demand_factor / max(self._supply_factor, 0.1)

        # Region multiplier
        region_mult = self.REGION_MULTIPLIERS.get(region, self.REGION_MULTIPLIERS["default"])

        # Model multiplier
        model_mult = {
            PriceModel.FIXED: 1.0,
            PriceModel.SPOT: market_factor,
            PriceModel.ON_DEMAND: 1.2,
            PriceModel.RESERVED: 0.7,
        }.get(model, 1.0)

        # Calculate
        gpu_cost = gpu_hours * gpu_base * region_mult * model_mult
        cpu_cost = cpu_hours * cpu_base * region_mult * model_mult
        ram_cost = ram_gb_hours * ram_base * region_mult
        storage_cost = storage_gb * storage_base

        total = gpu_cost + cpu_cost + ram_cost + storage_cost

        # Apply reputation discount
        total *= (1.0 - min(reputation_discount, 0.2))

        return PriceQuote(
            model=model,
            price_per_gpu_hour=gpu_base * region_mult * model_mult,
            price_per_cpu_hour=cpu_base * region_mult * model_mult,
            price_per_gb_ram_hour=ram_base * region_mult,
            price_per_gb_storage=storage_base,
            total_estimated=total,
            valid_until=time.time() + 300,  # 5 min validity
            region=region,
        )

    def update_demand(self, demand_factor: float) -> None:
        """Update demand factor (called by market oracle)."""
        self._demand_factor = max(0.1, min(demand_factor, 5.0))

    def update_supply(self, supply_factor: float) -> None:
        """Update supply factor."""
        self._supply_factor = max(0.1, min(supply_factor, 5.0))

    def get_spot_price(self, gpu_type: str = "default") -> float:
        """Get current spot price for a GPU type."""
        base = self.BASE_GPU_PRICES.get(gpu_type, self.BASE_GPU_PRICES["default"])
        return base * self._demand_factor / max(self._supply_factor, 0.1)
