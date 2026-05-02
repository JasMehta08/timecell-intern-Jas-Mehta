"""Shared test fixtures for the portfolio risk calculator."""

import pytest

# The exact portfolio from the assignment specification, used across all test files.
EXAMPLE_PORTFOLIO = {
    "total_value_inr": 10_000_000,
    "monthly_expenses_inr": 80_000,
    "assets": [
        {"name": "BTC", "allocation_pct": 30, "expected_crash_pct": -80},
        {"name": "NIFTY50", "allocation_pct": 40, "expected_crash_pct": -40},
        {"name": "GOLD", "allocation_pct": 20, "expected_crash_pct": -15},
        {"name": "CASH", "allocation_pct": 10, "expected_crash_pct": 0},
    ],
}


@pytest.fixture
def example_portfolio() -> dict:
    """Return a fresh copy of the assignment's example portfolio."""
    import copy
    return copy.deepcopy(EXAMPLE_PORTFOLIO)
