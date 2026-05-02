"""
Output formatters: ASCII table (flat and grouped), JSON, and catalog listing.
"""

from __future__ import annotations

import json
from dataclasses import asdict
from typing import Optional

from models import AssetPrice
from assets import ASSET_TYPES, ASSET_TO_TYPE, COUNTRY_PRESETS
from config import (
    GREEN, RED, DIM, BOLD, CYAN, YELLOW, RESET,
    load_user_config,
)


# ---------------------------------------------------------------------------
# Catalog browser  (--list)
# ---------------------------------------------------------------------------


def print_catalog() -> None:
    """Print the full asset catalog grouped by type, with user-default markers."""
    print(f"\n{BOLD}Available Assets{RESET}\n")

    config = load_user_config()
    user_defaults = set(config.get("default_assets", []))

    for type_name, assets in ASSET_TYPES.items():
        print(f"  {CYAN}{BOLD}{type_name}{RESET}")
        for name, (_, identifier, currency) in assets.items():
            marker = f" {GREEN}*{RESET}" if name in user_defaults else ""
            print(f"    {name:<12} {DIM}{identifier:<16}{RESET} {currency}{marker}")
        print()

    print(f"  {DIM}* = in your saved defaults{RESET}")

    print(f"\n{BOLD}Country Presets{RESET}\n")
    for code, (label, assets) in COUNTRY_PRESETS.items():
        print(
            f"  {YELLOW}--country {code}{RESET}  {label:<10} "
            f"{DIM}{', '.join(assets)}{RESET}"
        )
    print()


# ---------------------------------------------------------------------------
# Table formatter
# ---------------------------------------------------------------------------


def format_table(
    results: list[AssetPrice],
    fetch_time: str,
    group: bool = False,
) -> str:
    """Build a formatted ASCII table, optionally grouped by asset type."""
    if not results:
        return "  No data available."

    # Dynamic column widths
    w_asset  = max(len("Asset"),      *(len(r.name) for r in results))
    w_price  = max(len("Price"),      *(len(f"{r.price:,.2f}") for r in results))
    w_curr   = max(len("Currency"),   *(len(r.currency) for r in results))
    w_change = len("24h Change")
    w_time   = max(len("Timestamp"),  *(len(r.timestamp) for r in results))

    def sep() -> str:
        return (
            f"+-{'-' * w_asset}-+"
            f"-{'-' * w_price}-+"
            f"-{'-' * w_curr}-+"
            f"-{'-' * w_change}-+"
            f"-{'-' * w_time}-+"
        )

    def header_row() -> str:
        return (
            f"| {'Asset':<{w_asset}} "
            f"| {'Price':>{w_price}} "
            f"| {'Currency':<{w_curr}} "
            f"| {'24h Change':<{w_change}} "
            f"| {'Timestamp':<{w_time}} |"
        )

    def data_row(r: AssetPrice) -> str:
        if r.change_pct is None:
            change_str = f"{DIM}{'--':^{w_change}}{RESET}"
        else:
            arrow = "▲" if r.change_pct >= 0 else "▼"
            color = GREEN if r.change_pct >= 0 else RED
            inner = f"{arrow} {abs(r.change_pct):.2f}%"
            change_str = f"{color}{inner:>{w_change}}{RESET}"
        return (
            f"| {r.name:<{w_asset}} "
            f"| {r.price:>{w_price},.2f} "
            f"| {r.currency:<{w_curr}} "
            f"| {change_str} "
            f"| {r.timestamp:<{w_time}} |"
        )

    lines = [
        f"\n{BOLD}Asset Prices{RESET} {DIM}-- fetched at {fetch_time}{RESET}\n",
    ]

    if group:
        groups: dict[str, list[AssetPrice]] = {}
        for r in results:
            t = ASSET_TO_TYPE.get(r.name, "Other")
            groups.setdefault(t, []).append(r)

        for type_name, group_results in groups.items():
            lines.append(f"  {CYAN}{BOLD}{type_name}{RESET}")
            lines.append(sep())
            lines.append(header_row())
            lines.append(sep())
            for r in group_results:
                lines.append(data_row(r))
            lines.append(sep())
            lines.append("")
    else:
        lines.append(sep())
        lines.append(header_row())
        lines.append(sep())
        for r in results:
            lines.append(data_row(r))
        lines.append(sep())

    sources = {r.source for r in results}
    lines.append(f"{DIM}Sources: {', '.join(sorted(sources))}{RESET}")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# JSON formatter
# ---------------------------------------------------------------------------


def format_json(results: list[AssetPrice]) -> str:
    """Serialize results to pretty-printed JSON."""
    return json.dumps([asdict(r) for r in results], indent=2)
