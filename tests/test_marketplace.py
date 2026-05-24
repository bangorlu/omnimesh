"""Tests for marketplace pricing and bidding."""

import pytest
from omnimesh.marketplace.pricing import PricingEngine, PriceModel
from omnimesh.marketplace.bidding import BidAuction, Bid


class TestPricingEngine:
    def test_basic_quote(self):
        engine = PricingEngine()
        quote = engine.get_quote(gpu_hours=2, gpu_type="H100")
        assert quote.total_estimated > 0
        assert quote.price_per_gpu_hour > 0

    def test_spot_pricing(self):
        engine = PricingEngine()
        engine.update_demand(2.0)
        engine.update_supply(0.5)
        spot = engine.get_spot_price("H100")
        assert spot > engine.BASE_GPU_PRICES["H100"]

    def test_reserved_discount(self):
        engine = PricingEngine()
        on_demand = engine.get_quote(gpu_hours=10, model=PriceModel.ON_DEMAND)
        reserved = engine.get_quote(gpu_hours=10, model=PriceModel.RESERVED)
        assert reserved.total_estimated < on_demand.total_estimated


class TestBidAuction:
    def test_add_bid(self):
        auction = BidAuction(task_id="t1", max_budget=100)
        bid = Bid(node_id="n1", price_per_hour=0.5, reputation_score=80)
        assert auction.add_bid(bid)
        assert auction.bid_count == 1

    def test_reject_low_reputation(self):
        auction = BidAuction(task_id="t1", min_reputation=70)
        bid = Bid(node_id="n1", price_per_hour=0.5, reputation_score=30)
        assert not auction.add_bid(bid)

    def test_select_winner(self):
        auction = BidAuction(task_id="t1")
        auction.add_bid(Bid(node_id="n1", price_per_hour=2.0, reputation_score=90))
        auction.add_bid(Bid(node_id="n2", price_per_hour=0.5, reputation_score=60))
        winner = auction.close()
        assert winner is not None
        assert winner.accepted
