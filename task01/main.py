#!/usr/bin/env python3
"""
CLI entry point for the Portfolio Risk Calculator.

Usage:
    python main.py
    python main.py --portfolio sample_portfolio.json
    python main.py --scenario worst --json
"""

from __future__ import annotations

import argparse
import json
import logging
import sys

from portfolio_risk import compute_risk_metrics
from portfolio_risk.display import (
    print_allocation_chart,
    print_asset_breakdown,
    print_comparison,
    print_results,
)

logger = logging.getLogger(__name__)


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser."""
    parser = argparse.ArgumentParser(
        description="Portfolio Risk Calculator -- Timecell.ai Internship Assessment",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python main.py\n"
            "  python main.py --portfolio sample_portfolio.json\n"
            "  python main.py --scenario worst --json\n"
        ),
    )
    parser.add_argument(
        "--portfolio",
        type=str,
        default=None,
        help="Path to a JSON file containing the portfolio data.",
    )
    parser.add_argument(
        "--scenario",
        choices=["worst", "moderate", "both"],
        default="both",
        help="Crash scenario to evaluate (default: both).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="json_output",
        help="Output results as JSON instead of formatted text.",
    )
    return parser


# The example portfolio from the assignment specification.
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


def main() -> None:
    """Entry point: run the risk calculator with the example portfolio or a JSON file."""
    logging.basicConfig(
        level=logging.WARNING,
        format="%(levelname)s: %(message)s",
    )

    parser = build_parser()
    args = parser.parse_args()

    # Load portfolio data
    if args.portfolio:
        try:
            with open(args.portfolio, "r") as f:
                portfolio_data = json.load(f)
        except FileNotFoundError:
            logger.error("Portfolio file not found: %s", args.portfolio)
            sys.exit(1)
        except json.JSONDecodeError as e:
            logger.error("Invalid JSON in portfolio file: %s", e)
            sys.exit(1)
    else:
        portfolio_data = EXAMPLE_PORTFOLIO

    # Compute
    try:
        results = compute_risk_metrics(portfolio_data, scenario=args.scenario)
    except ValueError as e:
        logger.error("Invalid portfolio data: %s", e)
        sys.exit(1)

    # JSON mode — print and exit
    if args.json_output:
        print(json.dumps(results, indent=2))
        return

    # Pretty-print mode
    print_allocation_chart(portfolio_data)

    if args.scenario == "both":
        print_asset_breakdown(portfolio_data, severity=1.0)
        print_results(results["worst"], "Worst-Case")
        print_results(results["moderate"], "Moderate (50%)")
        print_comparison(results["worst"], results["moderate"])
    else:
        severity = 1.0 if args.scenario == "worst" else 0.5
        label = "Worst-Case" if args.scenario == "worst" else "Moderate (50%)"
        print_asset_breakdown(portfolio_data, severity=severity)
        print_results(results, label)


if __name__ == "__main__":
    main()
