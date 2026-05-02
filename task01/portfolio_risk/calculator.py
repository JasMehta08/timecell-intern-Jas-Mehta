"""
Core risk-metric computation.

All functions here are pure — no I/O, no print statements, no logging.
They accept data models and return plain dicts / floats.
"""

from __future__ import annotations

from .constants import CONCENTRATION_THRESHOLD_PCT, RUIN_THRESHOLD_MONTHS, Scenario
from .models import Asset, Portfolio
from .validation import validate_portfolio


def compute_crash_value(portfolio: Portfolio, severity: float = 1.0) -> float:
    """Compute total portfolio value after a crash scenario.

    Args:
        portfolio: The portfolio to evaluate.
        severity:  Multiplier for crash magnitude. 1.0 = full crash, 0.5 = moderate.

    Returns:
        Total post-crash value in INR.
    """
    return sum(
        asset.post_crash_value(portfolio.total_value_inr, severity)
        for asset in portfolio.assets
    )


def compute_asset_breakdown(portfolio: Portfolio, severity: float = 1.0) -> list[dict]:
    """Return per-asset pre/post crash values for detailed reporting."""
    breakdown: list[dict] = []
    for asset in portfolio.assets:
        pre = portfolio.total_value_inr * (asset.allocation_pct / 100.0)
        post = asset.post_crash_value(portfolio.total_value_inr, severity)
        loss = pre - post
        breakdown.append({
            "name": asset.name,
            "allocation_pct": asset.allocation_pct,
            "pre_crash_value": round(pre, 2),
            "post_crash_value": round(post, 2),
            "loss": round(loss, 2),
        })
    return breakdown


def compute_risk_metrics(portfolio_dict: dict, scenario: Scenario = "worst") -> dict:
    """Compute risk metrics for a portfolio.

    This is the main public API of the calculator.

    Args:
        portfolio_dict: Raw portfolio dictionary matching the assignment format.
        scenario:       ``"worst"`` for full crash, ``"moderate"`` for 50% crash,
                        ``"both"`` for side-by-side comparison.

    Returns:
        Dictionary of risk metrics.  If scenario="both", returns a dict with
        ``"worst"`` and ``"moderate"`` keys each containing the full metrics dict.

    Raises:
        ValueError: If the portfolio data is invalid or the scenario is unknown.
    """
    valid_scenarios = ("worst", "moderate", "both")
    if scenario not in valid_scenarios:
        raise ValueError(
            f"Unknown scenario '{scenario}'. Must be one of {valid_scenarios}."
        )

    portfolio = Portfolio.from_dict(portfolio_dict)
    warnings = validate_portfolio(portfolio)

    if scenario == "both":
        worst = _compute_single_scenario(portfolio, severity=1.0)
        moderate = _compute_single_scenario(portfolio, severity=0.5)
        worst["validation_warnings"] = warnings
        moderate["validation_warnings"] = warnings
        return {"worst": worst, "moderate": moderate}

    severity = 1.0 if scenario == "worst" else 0.5
    result = _compute_single_scenario(portfolio, severity)
    result["validation_warnings"] = warnings
    return result


def _compute_single_scenario(portfolio: Portfolio, severity: float) -> dict:
    """Compute metrics for a single crash scenario.

    Note on largest_risk_asset
    --------------------------
    The assignment defines this as the asset with the highest
    ``allocation * crash magnitude``.  This is a property of the asset's
    position in the portfolio, not of the scenario.  We intentionally do NOT
    scale by severity here — BTC at 30% allocation with -80% crash is always
    the biggest risk contributor regardless of whether we are modelling a
    worst or moderate crash.
    """
    post_crash_value = compute_crash_value(portfolio, severity)

    if portfolio.monthly_expenses_inr == 0:
        runway_months = float("inf")
    else:
        runway_months = post_crash_value / portfolio.monthly_expenses_inr

    ruin_test = "PASS" if runway_months > RUIN_THRESHOLD_MONTHS else "FAIL"

    # Use the Asset.risk_score property (allocation * |crash|).
    largest_risk_asset: str | None = None
    if portfolio.assets:
        largest_risk_asset = max(portfolio.assets, key=lambda a: a.risk_score).name

    concentration_warning = any(
        a.allocation_pct > CONCENTRATION_THRESHOLD_PCT for a in portfolio.assets
    )

    return {
        "post_crash_value": round(post_crash_value, 2),
        "runway_months": (
            round(runway_months, 2) if runway_months != float("inf") else float("inf")
        ),
        "ruin_test": ruin_test,
        "largest_risk_asset": largest_risk_asset,
        "concentration_warning": concentration_warning,
    }
