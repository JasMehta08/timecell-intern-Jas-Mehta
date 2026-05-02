"""
Tests for input validation and concentration warning boundary.
"""

import pytest
from portfolio_risk import compute_risk_metrics


# ───────────────────────────────────────────────────────────────────────────
# Hard errors (ValueError)
# ───────────────────────────────────────────────────────────────────────────

class TestValidationErrors:
    """These inputs are invalid and must raise ValueError."""

    def test_negative_allocation_raises(self):
        portfolio = {
            "total_value_inr": 1_000_000,
            "monthly_expenses_inr": 50_000,
            "assets": [
                {"name": "BAD", "allocation_pct": -10, "expected_crash_pct": -50},
            ],
        }
        with pytest.raises(ValueError, match="negative allocation"):
            compute_risk_metrics(portfolio)

    def test_negative_total_value_raises(self):
        portfolio = {
            "total_value_inr": -1_000_000,
            "monthly_expenses_inr": 50_000,
            "assets": [
                {"name": "GOLD", "allocation_pct": 100, "expected_crash_pct": -15},
            ],
        }
        with pytest.raises(ValueError, match="negative"):
            compute_risk_metrics(portfolio)

    def test_negative_expenses_raises(self):
        portfolio = {
            "total_value_inr": 1_000_000,
            "monthly_expenses_inr": -50_000,
            "assets": [
                {"name": "GOLD", "allocation_pct": 100, "expected_crash_pct": -15},
            ],
        }
        with pytest.raises(ValueError, match="negative"):
            compute_risk_metrics(portfolio)

    def test_missing_keys_raises(self):
        with pytest.raises(ValueError, match="missing required keys"):
            compute_risk_metrics({"assets": []})

    def test_invalid_asset_fields_raises(self):
        portfolio = {
            "total_value_inr": 1_000_000,
            "monthly_expenses_inr": 50_000,
            "assets": [{"name": "BAD", "wrong_field": 50}],
        }
        with pytest.raises(ValueError, match="invalid fields"):
            compute_risk_metrics(portfolio)


# ───────────────────────────────────────────────────────────────────────────
# Soft warnings (returned in validation_warnings list)
# ───────────────────────────────────────────────────────────────────────────

class TestValidationWarnings:
    """These inputs are valid but suspicious — warn, don't reject."""

    def test_allocation_not_100_warns(self):
        portfolio = {
            "total_value_inr": 1_000_000,
            "monthly_expenses_inr": 50_000,
            "assets": [
                {"name": "BTC", "allocation_pct": 50, "expected_crash_pct": -80},
            ],
        }
        result = compute_risk_metrics(portfolio)
        assert any("50%" in w for w in result["validation_warnings"])

    def test_positive_crash_warns(self):
        portfolio = {
            "total_value_inr": 1_000_000,
            "monthly_expenses_inr": 50_000,
            "assets": [
                {"name": "MAGIC", "allocation_pct": 100, "expected_crash_pct": 10},
            ],
        }
        result = compute_risk_metrics(portfolio)
        assert any("positive crash" in w for w in result["validation_warnings"])


# ───────────────────────────────────────────────────────────────────────────
# Concentration warning boundary (> 40%, NOT >= 40%)
# ───────────────────────────────────────────────────────────────────────────

class TestConcentrationWarning:
    """The > 40% boundary is a common source of off-by-one errors."""

    def test_exactly_40_percent_no_warning(self):
        portfolio = {
            "total_value_inr": 10_000_000,
            "monthly_expenses_inr": 80_000,
            "assets": [
                {"name": "NIFTY50", "allocation_pct": 40, "expected_crash_pct": -40},
                {"name": "GOLD", "allocation_pct": 30, "expected_crash_pct": -15},
                {"name": "CASH", "allocation_pct": 30, "expected_crash_pct": 0},
            ],
        }
        result = compute_risk_metrics(portfolio)
        assert result["concentration_warning"] is False

    def test_above_40_percent_triggers_warning(self):
        portfolio = {
            "total_value_inr": 10_000_000,
            "monthly_expenses_inr": 80_000,
            "assets": [
                {"name": "BTC", "allocation_pct": 50, "expected_crash_pct": -80},
                {"name": "CASH", "allocation_pct": 50, "expected_crash_pct": 0},
            ],
        }
        result = compute_risk_metrics(portfolio)
        assert result["concentration_warning"] is True

    def test_41_percent_triggers_warning(self):
        portfolio = {
            "total_value_inr": 10_000_000,
            "monthly_expenses_inr": 80_000,
            "assets": [
                {"name": "BTC", "allocation_pct": 41, "expected_crash_pct": -80},
                {"name": "CASH", "allocation_pct": 59, "expected_crash_pct": 0},
            ],
        }
        result = compute_risk_metrics(portfolio)
        assert result["concentration_warning"] is True
