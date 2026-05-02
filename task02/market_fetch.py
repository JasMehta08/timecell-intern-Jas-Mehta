#!/usr/bin/env python3
"""
Task 02: Live Market Data Fetch
Timecell.ai Summer Internship 2025 -- Technical Assessment

Fetches real-time prices for wealth-relevant assets from free public APIs
and displays them in a formatted terminal table, grouped by asset class.

Usage:
  python market_fetch.py                              # user defaults
  python market_fetch.py --country IN                 # Indian market preset
  python market_fetch.py --assets BTC NIFTY50 GOLD    # explicit selection
  python market_fetch.py --head 5                     # top 5 from preset
  python market_fetch.py --list                       # browse full catalog
  python market_fetch.py --set-default BTC NIFTY50    # save personal defaults
  python market_fetch.py --format json                # JSON output
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import datetime

from assets import ASSET_REGISTRY, COUNTRY_PRESETS, FALLBACK_ASSETS
from config import (
    IST,
    CACHE_TTL_SECONDS,
    GREEN, RED, RESET,
    load_user_config,
    save_user_config,
    get_default_assets,
)
from fetchers import fetch_all
from formatters import print_catalog, format_table, format_json

# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser with all flags."""
    parser = argparse.ArgumentParser(
        description="Fetch live market prices for wealth-relevant assets.",
        epilog=(
            "Examples:\n"
            "  python market_fetch.py --country IN          # Indian market view\n"
            "  python market_fetch.py --assets BTC ETH SOL  # just crypto\n"
            "  python market_fetch.py --head 3              # top 3 from preset\n"
            "  python market_fetch.py --set-default BTC NIFTY50 GOLD\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    # Asset selection (mutually exclusive: --assets vs --country)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument(
        "--assets",
        nargs="+",
        metavar="ASSET",
        help="Explicit list of assets to fetch (see --list for options)",
    )
    selection.add_argument(
        "--country",
        choices=list(COUNTRY_PRESETS.keys()),
        metavar="CODE",
        help=(
            "Country preset ("
            + ", ".join(f"{k}={v[0]}" for k, v in COUNTRY_PRESETS.items())
            + ")"
        ),
    )

    # Slicing
    slice_group = parser.add_mutually_exclusive_group()
    slice_group.add_argument(
        "--head", type=int, metavar="N",
        help="Show only the first N assets from the selected list",
    )
    slice_group.add_argument(
        "--tail", type=int, metavar="N",
        help="Show only the last N assets from the selected list",
    )

    # Display
    parser.add_argument(
        "--format", dest="output_format",
        choices=["table", "json"], default="table",
        help="Output format (default: table)",
    )
    parser.add_argument(
        "--group", action="store_true",
        help="Group output table by asset type",
    )
    parser.add_argument(
        "--no-cache", action="store_true",
        help=f"Bypass the file cache (TTL: {CACHE_TTL_SECONDS}s)",
    )

    # Catalog and config
    parser.add_argument(
        "--list", action="store_true",
        help="Show all available assets and country presets, then exit",
    )
    parser.add_argument(
        "--set-default", nargs="+", metavar="ASSET",
        help="Save a personal default asset list for future runs",
    )
    parser.add_argument(
        "--clear-default", action="store_true",
        help="Remove your saved default and revert to built-in fallback",
    )

    return parser


def resolve_assets(args: argparse.Namespace) -> list[str]:
    """Determine which assets to fetch based on CLI args and saved config."""
    if args.assets:
        names = args.assets
    elif args.country:
        _, names = COUNTRY_PRESETS[args.country]
    else:
        names = get_default_assets()

    valid: list[str] = []
    for n in names:
        upper = n.upper()
        if upper in ASSET_REGISTRY:
            valid.append(upper)
        else:
            log.warning(
                "Unknown asset '%s' -- skipping. Use --list to see options.", n,
            )

    if not valid:
        log.error("No valid assets selected. Use --list to see available assets.")
        sys.exit(1)

    if args.head:
        valid = valid[: args.head]
    elif args.tail:
        valid = valid[-args.tail :]

    return valid


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main() -> None:
    """Entry point."""
    args = build_parser().parse_args()

    # --list: show catalog and exit
    if args.list:
        print_catalog()
        return

    # --set-default: persist and exit
    if args.set_default:
        validated = [a.upper() for a in args.set_default if a.upper() in ASSET_REGISTRY]
        invalid = [a for a in args.set_default if a.upper() not in ASSET_REGISTRY]
        if invalid:
            log.warning("Ignoring unknown assets: %s", ", ".join(invalid))
        if not validated:
            print(f"{RED}No valid assets to save. Use --list to see options.{RESET}")
            sys.exit(1)
        config = load_user_config()
        config["default_assets"] = validated
        save_user_config(config)
        print(f"{GREEN}Saved default assets:{RESET} {', '.join(validated)}")
        return

    # --clear-default: remove and exit
    if args.clear_default:
        config = load_user_config()
        config.pop("default_assets", None)
        save_user_config(config)
        print(
            f"{GREEN}Cleared saved defaults. "
            f"Using fallback: {', '.join(FALLBACK_ASSETS)}{RESET}"
        )
        return

    # Normal run: resolve assets, fetch, display
    asset_names = resolve_assets(args)
    fetch_time = datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S IST")

    results, errors = fetch_all(asset_names, use_cache=not args.no_cache)

    if args.output_format == "json":
        print(format_json(results))
    else:
        should_group = args.group or len(results) > 4
        print(format_table(results, fetch_time, group=should_group))

    if errors:
        print(f"\n{RED}Fetch errors:{RESET}")
        for err in errors:
            print(f"  {RED}x{RESET} {err}")

    if not results:
        print(
            f"\n{RED}All fetches failed. "
            f"Check your internet connection and try again.{RESET}"
        )
        sys.exit(1)


if __name__ == "__main__":
    main()
