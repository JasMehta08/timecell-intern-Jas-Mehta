"""
Tests for Asset and Portfolio dataclasses.
"""

import pytest
from portfolio_risk import Asset, Portfolio


class TestAsset:
    """Tests for the Asset dataclass methods."""

    def test_risk_score_btc(self):
        asset = Asset(name="BTC", allocation_pct=30, expected_crash_pct=-80)
        assert asset.risk_score == 2400

    def test_risk_score_cash_is_zero(self):
        asset = Asset(name="CASH", allocation_pct=10, expected_crash_pct=0)
        assert asset.risk_score == 0

    def test_post_crash_value_btc(self):
        asset = Asset(name="BTC", allocation_pct=30, expected_crash_pct=-80)
        # 10M * 0.30 * (1 - 0.80) = 3M * 0.20 = 600,000
        assert abs(asset.post_crash_value(10_000_000, severity=1.0) - 600_000.0) < 0.01

    def test_post_crash_value_moderate(self):
        asset = Asset(name="BTC", allocation_pct=30, expected_crash_pct=-80)
        # 10M * 0.30 * (1 - 0.40) = 3M * 0.60 = 1,800,000
        assert asset.post_crash_value(10_000_000, severity=0.5) == 1_800_000.0

    def test_post_crash_value_no_crash(self):
        asset = Asset(name="CASH", allocation_pct=10, expected_crash_pct=0)
        assert asset.post_crash_value(10_000_000) == 1_000_000.0


class TestPortfolioFromDict:
    """Tests for Portfolio.from_dict() parsing."""

    def test_valid_dict(self):
        data = {
            "total_value_inr": 1_000_000,
            "monthly_expenses_inr": 50_000,
            "assets": [
                {"name": "BTC", "allocation_pct": 100, "expected_crash_pct": -80},
            ],
        }
        p = Portfolio.from_dict(data)
        assert p.total_value_inr == 1_000_000
        assert len(p.assets) == 1
        assert p.assets[0].name == "BTC"

    def test_missing_keys_raises(self):
        with pytest.raises(ValueError, match="missing required keys"):
            Portfolio.from_dict({"assets": []})

    def test_invalid_asset_fields_raises(self):
        data = {
            "total_value_inr": 1_000_000,
            "monthly_expenses_inr": 50_000,
            "assets": [{"name": "BAD", "wrong_field": 50}],
        }
        with pytest.raises(ValueError, match="invalid fields"):
            Portfolio.from_dict(data)

    def test_empty_assets(self):
        data = {
            "total_value_inr": 1_000_000,
            "monthly_expenses_inr": 50_000,
            "assets": [],
        }
        p = Portfolio.from_dict(data)
        assert p.assets == []
