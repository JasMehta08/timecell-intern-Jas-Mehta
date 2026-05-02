"""
Terminal display helpers.

Presentation only — no business logic lives here.
Every function takes pre-computed data and prints it.
"""

from __future__ import annotations

from .calculator import compute_asset_breakdown
from .models import Portfolio


# ---------------------------------------------------------------------------
# Formatting
# ---------------------------------------------------------------------------

def format_inr(value: float) -> str:
    """Format a number in Indian numbering style (lakhs / crores).

    Values >= 1 Cr are shown as ``X.XX Cr``, values >= 1 L as ``X.XX L``,
    and smaller values as comma-formatted decimals.
    """
    if abs(value) >= 1_00_00_000:
        return f"{value / 1_00_00_000:.2f} Cr"
    if abs(value) >= 1_00_000:
        return f"{value / 1_00_000:.2f} L"
    return f"{value:,.2f}"


# ---------------------------------------------------------------------------
# Charts and tables
# ---------------------------------------------------------------------------

def print_allocation_chart(portfolio_dict: dict, bar_width: int = 40) -> None:
    """Print a CLI bar chart of portfolio allocation.

    Uses Unicode block characters — no external plotting libraries required.
    """
    assets = portfolio_dict["assets"]
    if not assets:
        print("\n  No assets to display.\n")
        return

    max_name_len = max(len(a["name"]) for a in assets)

    print("\n  Portfolio Allocation")
    print("  " + "-" * (max_name_len + bar_width + 12))

    for asset in assets:
        name = asset["name"].ljust(max_name_len)
        pct = asset["allocation_pct"]
        filled = int((pct / 100) * bar_width)
        bar = "█" * filled + "░" * (bar_width - filled)
        print(f"  {name} |{bar}| {pct:>5.1f}%")

    print()


def print_asset_breakdown(portfolio_dict: dict, severity: float = 1.0) -> None:
    """Print per-asset crash breakdown table."""
    portfolio = Portfolio.from_dict(portfolio_dict)
    breakdown = compute_asset_breakdown(portfolio, severity)

    if not breakdown:
        return

    max_name = max(len(b["name"]) for b in breakdown)
    header_name = "Asset".ljust(max_name)
    print(f"  {header_name}  {'Pre-Crash':>14}  {'Post-Crash':>14}  {'Loss':>14}")
    print(f"  {'-' * max_name}  {'-' * 14}  {'-' * 14}  {'-' * 14}")

    for b in breakdown:
        name = b["name"].ljust(max_name)
        pre = format_inr(b["pre_crash_value"])
        post = format_inr(b["post_crash_value"])
        loss = format_inr(b["loss"])
        print(f"  {name}  {pre:>14}  {post:>14}  {loss:>14}")
    print()


# ---------------------------------------------------------------------------
# Results
# ---------------------------------------------------------------------------

def print_results(results: dict, scenario_label: str = "Worst-Case") -> None:
    """Print risk metrics in a clean, readable format."""
    print(f"\n{'=' * 55}")
    print(f"  Risk Metrics -- {scenario_label} Scenario")
    print(f"{'=' * 55}")
    print(f"  Post-crash value : INR {results['post_crash_value']:>15,.2f}")

    if results["runway_months"] == float("inf"):
        print("  Runway (months)  : unlimited (no expenses)")
    else:
        print(f"  Runway (months)  : {results['runway_months']:>15.1f}")

    ruin_marker = "PASS" if results["ruin_test"] == "PASS" else "** FAIL **"
    print(f"  Ruin test        : {ruin_marker}")
    print(f"  Largest risk     : {results['largest_risk_asset'] or 'N/A'}")

    conc = "** WARNING **" if results["concentration_warning"] else "OK"
    print(f"  Concentration    : {conc}")

    if results.get("validation_warnings"):
        print("\n  Validation Warnings:")
        for w in results["validation_warnings"]:
            print(f"    ! {w}")
    print()


def print_comparison(worst: dict, moderate: dict) -> None:
    """Print a side-by-side comparison table of worst vs. moderate scenarios."""
    print(f"\n{'=' * 55}")
    print("  Scenario Comparison")
    print(f"{'=' * 55}")
    print(f"  {'Metric':<22} {'Worst-Case':>14} {'Moderate':>14}")
    print(f"  {'-' * 22} {'-' * 14} {'-' * 14}")

    w_pcv = format_inr(worst["post_crash_value"])
    m_pcv = format_inr(moderate["post_crash_value"])
    print(f"  {'Post-crash value':<22} {w_pcv:>14} {m_pcv:>14}")

    def _fmt_runway(val: float) -> str:
        return "inf" if val == float("inf") else f"{val:.1f}"

    w_run = _fmt_runway(worst["runway_months"])
    m_run = _fmt_runway(moderate["runway_months"])
    print(f"  {'Runway (months)':<22} {w_run:>14} {m_run:>14}")

    print(f"  {'Ruin test':<22} {worst['ruin_test']:>14} {moderate['ruin_test']:>14}")

    w_risk = worst["largest_risk_asset"] or "N/A"
    m_risk = moderate["largest_risk_asset"] or "N/A"
    print(f"  {'Largest risk':<22} {w_risk:>14} {m_risk:>14}")

    w_conc = "WARNING" if worst["concentration_warning"] else "OK"
    m_conc = "WARNING" if moderate["concentration_warning"] else "OK"
    print(f"  {'Concentration':<22} {w_conc:>14} {m_conc:>14}")
    print()
