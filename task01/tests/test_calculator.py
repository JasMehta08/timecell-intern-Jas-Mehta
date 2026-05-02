"""
Tests for core risk-metric computation.

Covers: example portfolio verification, edge cases, scenario modes.
"""

import pytest
from portfolio_risk import compute_risk_metrics, compute_asset_breakdown, Portfolio
from .conftest import EXAMPLE_PORTFOLIO


# ───────────────────────────────────────────────────────────────────────────
# Example portfolio (hand-verified against the assignment spec)
# ───────────────────────────────────────────────────────────────────────────

class TestExamplePortfolio:
    """Verify every metric against hand-calculated values.

    BTC:     30,00,000 * 0.20 =  6,00,000
    NIFTY50: 40,00,000 * 0.60 = 24,00,000
    GOLD:    20,00,000 * 0.85 = 17,00,000
    CASH:    10,00,000 * 1.00 = 10,00,000
    Total post-crash = 57,00,000
    Runway = 57,00,000 / 80,000 = 71.25 months
    """

    def test_post_crash_value(self):
        result = compute_risk_metrics(EXAMPLE_PORTFOLIO, scenario="worst")
        assert result["post_crash_value"] == 5_700_000.0

    def test_runway_months(self):
        result = compute_risk_metrics(EXAMPLE_PORTFOLIO, scenario="worst")
        assert result["runway_months"] == 71.25

    def test_ruin_test_passes(self):
        result = compute_risk_metrics(EXAMPLE_PORTFOLIO, scenario="worst")
        assert result["ruin_test"] == "PASS"

    def test_largest_risk_asset_is_btc(self):
        """BTC risk = 30 * 80 = 2400, highest of all assets."""
        result = compute_risk_metrics(EXAMPLE_PORTFOLIO, scenario="worst")
        assert result["largest_risk_asset"] == "BTC"

    def test_concentration_warning_false(self):
        """NIFTY50 is at exactly 40% — strict > means no warning."""
        result = compute_risk_metrics(EXAMPLE_PORTFOLIO, scenario="worst")
        assert result["concentration_warning"] is False

    def test_no_validation_warnings(self):
        result = compute_risk_metrics(EXAMPLE_PORTFOLIO, scenario="worst")
        assert result["validation_warnings"] == []


# ───────────────────────────────────────────────────────────────────────────
# Edge cases
# ───────────────────────────────────────────────────────────────────────────

class TestEdgeCases:
    """Edge cases that most candidates miss."""

    def test_all_cash_portfolio(self):
        portfolio = {
            "total_value_inr": 5_000_000,
            "monthly_expenses_inr": 100_000,
            "assets": [
                {"name": "CASH", "allocation_pct": 100, "expected_crash_pct": 0},
            ],
        }
        result = compute_risk_metrics(portfolio)
        assert result["post_crash_value"] == 5_000_000.0
        assert result["runway_months"] == 50.0
        assert result["ruin_test"] == "PASS"
        assert result["concentration_warning"] is True

    def test_zero_expenses_gives_infinite_runway(self):
        portfolio = {
            "total_value_inr": 1_000_000,
            "monthly_expenses_inr": 0,
            "assets": [
                {"name": "GOLD", "allocation_pct": 100, "expected_crash_pct": -15},
            ],
        }
        result = compute_risk_metrics(portfolio)
        assert result["runway_months"] == float("inf")
        assert result["ruin_test"] == "PASS"

    def test_empty_assets(self):
        portfolio = {
            "total_value_inr": 1_000_000,
            "monthly_expenses_inr": 50_000,
            "assets": [],
        }
        result = compute_risk_metrics(portfolio)
        assert result["post_crash_value"] == 0.0
        assert result["runway_months"] == 0.0
        assert result["ruin_test"] == "FAIL"
        assert result["largest_risk_asset"] is None

    def test_single_asset_full_allocation(self):
        portfolio = {
            "total_value_inr": 2_000_000,
            "monthly_expenses_inr": 50_000,
            "assets": [
                {"name": "BTC", "allocation_pct": 100, "expected_crash_pct": -80},
            ],
        }
        result = compute_risk_metrics(portfolio)
        assert result["post_crash_value"] == 400_000.0
        assert result["runway_months"] == 8.0
        assert result["ruin_test"] == "FAIL"
        assert result["largest_risk_asset"] == "BTC"
        assert result["concentration_warning"] is True

    def test_zero_value_portfolio(self):
        portfolio = {
            "total_value_inr": 0,
            "monthly_expenses_inr": 50_000,
            "assets": [
                {"name": "BTC", "allocation_pct": 100, "expected_crash_pct": -80},
            ],
        }
        result = compute_risk_metrics(portfolio)
        assert result["post_crash_value"] == 0.0
        assert result["runway_months"] == 0.0
        assert result["ruin_test"] == "FAIL"

    def test_ruin_boundary_exactly_12_months_fails(self):
        """Exactly 12 months is NOT > 12, so ruin_test should FAIL."""
        portfolio = {
            "total_value_inr": 1_200_000,
            "monthly_expenses_inr": 100_000,
            "assets": [
                {"name": "CASH", "allocation_pct": 100, "expected_crash_pct": 0},
            ],
        }
        result = compute_risk_metrics(portfolio)
        assert result["runway_months"] == 12.0
        assert result["ruin_test"] == "FAIL"

    def test_zero_expenses_and_empty_assets(self):
        """Edge combo: no assets, no expenses — $0 with infinite runway."""
        portfolio = {
            "total_value_inr": 0,
            "monthly_expenses_inr": 0,
            "assets": [],
        }
        result = compute_risk_metrics(portfolio)
        assert result["post_crash_value"] == 0.0
        assert result["runway_months"] == float("inf")
        assert result["ruin_test"] == "PASS"
        assert result["largest_risk_asset"] is None


# ───────────────────────────────────────────────────────────────────────────
# Scenario modes
# ───────────────────────────────────────────────────────────────────────────

class TestScenarios:
    """Tests for the moderate and both scenario modes."""

    def test_moderate_scenario_values(self):
        """Moderate = 50% of crash magnitude.
        BTC:     30L * 0.60 = 18L  |  NIFTY50: 40L * 0.80 = 32L
        GOLD:    20L * 0.925= 18.5L|  CASH:    10L * 1.00 = 10L
        Total = 78.5L = 7,850,000
        """
        result = compute_risk_metrics(EXAMPLE_PORTFOLIO, scenario="moderate")
        assert result["post_crash_value"] == 7_850_000.0
        assert result["runway_months"] == 98.12

    def test_both_scenarios_returns_two_keys(self):
        result = compute_risk_metrics(EXAMPLE_PORTFOLIO, scenario="both")
        assert "worst" in result
        assert "moderate" in result

    def test_both_scenarios_worst_less_than_moderate(self):
        result = compute_risk_metrics(EXAMPLE_PORTFOLIO, scenario="both")
        assert result["worst"]["post_crash_value"] < result["moderate"]["post_crash_value"]

    def test_moderate_runway_higher_than_worst(self):
        result = compute_risk_metrics(EXAMPLE_PORTFOLIO, scenario="both")
        assert result["moderate"]["runway_months"] > result["worst"]["runway_months"]

    def test_largest_risk_same_across_scenarios(self):
        """Risk ranking is a portfolio property, not scenario-dependent."""
        result = compute_risk_metrics(EXAMPLE_PORTFOLIO, scenario="both")
        assert result["worst"]["largest_risk_asset"] == result["moderate"]["largest_risk_asset"]

    def test_invalid_scenario_raises(self):
        with pytest.raises(ValueError, match="Unknown scenario"):
            compute_risk_metrics(EXAMPLE_PORTFOLIO, scenario="extreme")


# ───────────────────────────────────────────────────────────────────────────
# Asset breakdown
# ───────────────────────────────────────────────────────────────────────────

class TestAssetBreakdown:
    """Tests for per-asset crash breakdown."""

    def test_breakdown_count(self):
        portfolio = Portfolio.from_dict(EXAMPLE_PORTFOLIO)
        breakdown = compute_asset_breakdown(portfolio, severity=1.0)
        assert len(breakdown) == 4

    def test_breakdown_btc_values(self):
        portfolio = Portfolio.from_dict(EXAMPLE_PORTFOLIO)
        breakdown = compute_asset_breakdown(portfolio, severity=1.0)
        btc = breakdown[0]
        assert btc["name"] == "BTC"
        assert btc["pre_crash_value"] == 3_000_000.0
        assert btc["post_crash_value"] == 600_000.0
        assert btc["loss"] == 2_400_000.0

    def test_breakdown_cash_no_loss(self):
        portfolio = Portfolio.from_dict(EXAMPLE_PORTFOLIO)
        breakdown = compute_asset_breakdown(portfolio, severity=1.0)
        cash = breakdown[3]
        assert cash["name"] == "CASH"
        assert cash["loss"] == 0.0

    def test_breakdown_total_matches_crash_value(self):
        """Sum of per-asset post-crash values must equal total crash value."""
        portfolio = Portfolio.from_dict(EXAMPLE_PORTFOLIO)
        breakdown = compute_asset_breakdown(portfolio, severity=1.0)
        total_from_breakdown = sum(b["post_crash_value"] for b in breakdown)
        result = compute_risk_metrics(EXAMPLE_PORTFOLIO, scenario="worst")
        assert abs(total_from_breakdown - result["post_crash_value"]) < 0.01
