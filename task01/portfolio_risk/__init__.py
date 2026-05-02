"""
Portfolio Risk Calculator — Timecell.ai Internship Assessment

Public API:
    compute_risk_metrics(portfolio_dict, scenario="worst") -> dict
    compute_crash_value(portfolio, severity=1.0) -> float
    compute_asset_breakdown(portfolio, severity=1.0) -> list[dict]
    validate_portfolio(portfolio) -> list[str]

Data models:
    Asset, Portfolio

Display helpers:
    format_inr, print_allocation_chart, print_asset_breakdown,
    print_results, print_comparison
"""

from .calculator import compute_asset_breakdown, compute_crash_value, compute_risk_metrics
from .constants import CONCENTRATION_THRESHOLD_PCT, RUIN_THRESHOLD_MONTHS, Scenario
from .display import (
    format_inr,
    print_allocation_chart,
    print_asset_breakdown,
    print_comparison,
    print_results,
)
from .models import Asset, Portfolio
from .validation import validate_portfolio

__all__ = [
    # Core API
    "compute_risk_metrics",
    "compute_crash_value",
    "compute_asset_breakdown",
    "validate_portfolio",
    # Models
    "Asset",
    "Portfolio",
    # Constants
    "CONCENTRATION_THRESHOLD_PCT",
    "RUIN_THRESHOLD_MONTHS",
    "Scenario",
    # Display
    "format_inr",
    "print_allocation_chart",
    "print_asset_breakdown",
    "print_results",
    "print_comparison",
]
