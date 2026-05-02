"""
Tests for display helpers and INR formatting.

These are smoke tests — they verify the functions don't crash
and spot-check key strings in the output.
"""

import json
from portfolio_risk import (
    compute_risk_metrics,
    format_inr,
    print_allocation_chart,
    print_results,
    print_comparison,
)
from .conftest import EXAMPLE_PORTFOLIO


# ───────────────────────────────────────────────────────────────────────────
# INR formatter
# ───────────────────────────────────────────────────────────────────────────

class TestFormatInr:
    """Tests for Indian numbering format."""

    def test_crores(self):
        assert format_inr(1_50_00_000) == "1.50 Cr"

    def test_lakhs(self):
        assert format_inr(57_00_000) == "57.00 L"

    def test_small_value(self):
        assert format_inr(50_000) == "50,000.00"

    def test_zero(self):
        assert format_inr(0) == "0.00"


# ───────────────────────────────────────────────────────────────────────────
# Print functions (smoke tests)
# ───────────────────────────────────────────────────────────────────────────

class TestDisplay:
    """Smoke tests for print functions — they should never raise."""

    def test_print_chart(self, capsys):
        print_allocation_chart(EXAMPLE_PORTFOLIO)
        captured = capsys.readouterr()
        assert "BTC" in captured.out
        assert "NIFTY50" in captured.out
        assert "30.0%" in captured.out

    def test_print_chart_empty_assets(self, capsys):
        print_allocation_chart({"assets": []})
        captured = capsys.readouterr()
        assert "No assets" in captured.out

    def test_print_results(self, capsys):
        result = compute_risk_metrics(EXAMPLE_PORTFOLIO, scenario="worst")
        print_results(result)
        captured = capsys.readouterr()
        assert "5,700,000" in captured.out
        assert "PASS" in captured.out

    def test_print_results_fail_scenario(self, capsys):
        portfolio = {
            "total_value_inr": 500_000,
            "monthly_expenses_inr": 100_000,
            "assets": [
                {"name": "BTC", "allocation_pct": 100, "expected_crash_pct": -80},
            ],
        }
        result = compute_risk_metrics(portfolio)
        print_results(result)
        captured = capsys.readouterr()
        assert "FAIL" in captured.out

    def test_print_comparison(self, capsys):
        result = compute_risk_metrics(EXAMPLE_PORTFOLIO, scenario="both")
        print_comparison(result["worst"], result["moderate"])
        captured = capsys.readouterr()
        assert "Worst-Case" in captured.out
        assert "Moderate" in captured.out

    def test_json_output_is_valid(self):
        result = compute_risk_metrics(EXAMPLE_PORTFOLIO, scenario="both")
        output = json.dumps(result)
        parsed = json.loads(output)
        assert parsed["worst"]["post_crash_value"] == 5_700_000.0
        assert parsed["moderate"]["post_crash_value"] == 7_850_000.0
