"""
Portfolio validation logic.

Separates hard errors (ValueError) from soft warnings (returned as strings).
Warnings are also emitted via the logging module for CLI visibility.
"""

from __future__ import annotations

import logging

from .models import Portfolio

logger = logging.getLogger(__name__)


def validate_portfolio(portfolio: Portfolio) -> list[str]:
    """Validate portfolio data.

    Returns a list of non-fatal warning strings (e.g. allocations != 100%).
    Raises ValueError for invalid data that cannot be meaningfully processed
    (negative values, negative allocations).
    """
    warnings: list[str] = []

    if portfolio.total_value_inr < 0:
        raise ValueError("Total portfolio value cannot be negative.")

    if portfolio.monthly_expenses_inr < 0:
        raise ValueError("Monthly expenses cannot be negative.")

    for asset in portfolio.assets:
        if asset.allocation_pct < 0:
            raise ValueError(
                f"Asset '{asset.name}' has negative allocation: "
                f"{asset.allocation_pct}%"
            )
        if asset.expected_crash_pct > 0:
            warnings.append(
                f"Asset '{asset.name}' has positive crash percentage "
                f"({asset.expected_crash_pct}%). "
                "Crash percentages are typically negative or zero."
            )

    total_allocation = sum(a.allocation_pct for a in portfolio.assets)
    if portfolio.assets and abs(total_allocation - 100.0) > 0.01:
        warnings.append(
            f"Asset allocations sum to {total_allocation}%, not 100%. "
            "Results may not reflect actual portfolio composition."
        )

    for w in warnings:
        logger.warning(w)

    return warnings
