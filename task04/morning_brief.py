"""
Task 04: Morning Brief — AI Daily Portfolio Intelligence
Timecell.ai Internship Assessment — Open Problem

A CLI tool wealth managers run each morning. It fetches overnight market moves
for every asset in the client's portfolio, runs a fresh risk analysis, and
uses Claude via AWS Bedrock to generate a one-page intelligence brief:
the overnight headline, how it affects THIS specific portfolio, and a
ready-to-use talking point for the morning client call.

Integrates all three prior tasks:
  Task 01  ->  portfolio_risk.compute_risk_metrics, format_inr
  Task 02  ->  market_fetch.fetch_all, ASSET_REGISTRY
  Task 03  ->  boto3 / Bedrock call pattern + .env config

Usage:
    python morning_brief.py                             # built-in example portfolio
    python morning_brief.py --portfolio client.json    # custom portfolio
    python morning_brief.py --client "Mr. Mehta"       # personalise the talking point
    python morning_brief.py --no-cache                 # bypass the market-data cache
    python morning_brief.py --provider groq            # use free Groq fallback
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import sys
import textwrap
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

# ---------------------------------------------------------------------------
# Logging — must be configured BEFORE importing task02 (which calls basicConfig)
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Path setup — import from task01 and task02 without installing them as packages
# ---------------------------------------------------------------------------

_ROOT = Path(__file__).parent.parent   # TimeCell/
sys.path.insert(0, str(_ROOT / "task01"))
sys.path.insert(0, str(_ROOT / "task02"))

try:
    from portfolio_risk import compute_risk_metrics, format_inr  # task01
except ImportError as exc:
    log.error("Could not import task01/portfolio_risk.py: %s", exc)
    sys.exit(1)

try:
    from market_fetch import fetch_all, ASSET_REGISTRY  # task02
except ImportError as exc:
    log.error("Could not import task02/market_fetch.py: %s\n"
              "Install deps: pip install -r ../task02/requirements.txt", exc)
    sys.exit(1)

# Suppress the verbose per-asset fetch logs from task02
logging.getLogger("market_fetch").setLevel(logging.WARNING)

# ---------------------------------------------------------------------------
# Config — mirrors task03/config.py; reads from .env in task03/ or repo root
# ---------------------------------------------------------------------------

try:
    from dotenv import load_dotenv
    for _env in [_ROOT / "task03" / ".env", _ROOT / ".env", Path(".env")]:
        if _env.exists():
            load_dotenv(_env)
            break
except ImportError:
    pass  # env vars must be set manually if dotenv is missing

AWS_REGION    = os.getenv("AWS_REGION", "us-east-1")
BEDROCK_MODEL = os.getenv("BEDROCK_MODEL_ID", "anthropic.claude-3-5-sonnet-20241022-v2:0")
GROQ_API_KEY  = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL    = os.getenv("GROQ_MODEL_ID", "llama-3.3-70b-versatile")
GROQ_API_URL  = "https://api.groq.com/openai/v1/chat/completions"

IST = ZoneInfo("Asia/Kolkata")

# ---------------------------------------------------------------------------
# ANSI colours
# ---------------------------------------------------------------------------

GREEN  = "\033[92m"
RED    = "\033[91m"
YELLOW = "\033[93m"
CYAN   = "\033[96m"
BOLD   = "\033[1m"
DIM    = "\033[2m"
RESET  = "\033[0m"

# ---------------------------------------------------------------------------
# Built-in example portfolio (same as Tasks 01-03)
# ---------------------------------------------------------------------------

_EXAMPLE_PORTFOLIO: dict = {
    "total_value_inr": 10_000_000,
    "monthly_expenses_inr": 80_000,
    "assets": [
        {"name": "BTC",     "allocation_pct": 30, "expected_crash_pct": -80},
        {"name": "NIFTY50", "allocation_pct": 40, "expected_crash_pct": -40},
        {"name": "GOLD",    "allocation_pct": 20, "expected_crash_pct": -15},
        {"name": "CASH",    "allocation_pct": 10, "expected_crash_pct":   0},
    ],
}

# ---------------------------------------------------------------------------
# Step 1: Resolve which portfolio assets have live market data
# ---------------------------------------------------------------------------


def get_fetchable_assets(portfolio: dict) -> list[str]:
    """Return asset names from the portfolio that exist in the Task 02 market catalog."""
    valid: list[str] = []
    for asset in portfolio["assets"]:
        name = asset["name"].upper()
        if name in ASSET_REGISTRY:
            valid.append(name)
        else:
            log.debug("'%s' not in market catalog — skipping live fetch", name)
    return valid


def summarise_market_moves(prices: list) -> str:
    """Build plain-text market moves for the AI prompt."""
    lines = []
    for p in prices:
        if p.change_pct is None:
            lines.append(f"  {p.name}: {p.price:,.2f} {p.currency}  (no change data)")
        else:
            direction = "up" if p.change_pct >= 0 else "down"
            lines.append(
                f"  {p.name}: {p.price:,.2f} {p.currency}  "
                f"{abs(p.change_pct):.2f}% {direction} in 24h"
            )
    return "\n".join(lines) if lines else "  No live market data available."


# ---------------------------------------------------------------------------
# Step 2: Risk analysis (Task 01)
# ---------------------------------------------------------------------------


def get_risk_summary(portfolio: dict) -> dict:
    """Compute worst-case risk metrics using Task 01's engine."""
    return compute_risk_metrics(portfolio, scenario="worst")


# ---------------------------------------------------------------------------
# Step 3: AI brief generation
# ---------------------------------------------------------------------------

_SYSTEM_PROMPT = (
    "You are a senior wealth advisor at a boutique Indian family office. "
    "You help portfolio managers start every day with clarity and confidence. "
    "Your morning briefs are concise, specific, and never vague — "
    "you speak in crores and lakhs, reference Sensex and NIFTY by name, "
    "and understand that your clients are sophisticated Indian HNIs. "
    "Respond with a single valid JSON object and nothing else outside it."
)


def _build_user_prompt(
    portfolio: dict,
    risk: dict,
    market_summary: str,
    client_name: str,
    today: str,
) -> str:
    total      = portfolio["total_value_inr"]
    expenses   = portfolio["monthly_expenses_inr"]
    holdings   = ", ".join(
        f"{a['name']} ({a['allocation_pct']}%)" for a in portfolio["assets"]
    )
    post_crash = format_inr(risk["post_crash_value"])
    runway     = (
        f"{risk['runway_months']:.0f}"
        if risk["runway_months"] != float("inf") else "unlimited"
    )
    client_line = f"Client name: {client_name}" if client_name else "Client: not specified"

    return f"""\
Date: {today}
{client_line}

Portfolio snapshot:
  Total value  : INR {total:,.0f}  ({format_inr(total)})
  Monthly draw : INR {expenses:,.0f}
  Holdings     : {holdings}

Risk analysis (worst-case crash scenario):
  Post-crash value       : {post_crash}
  Runway                 : {runway} months
  Largest risk asset     : {risk['largest_risk_asset']}
  Ruin test (12-mo surv.): {risk['ruin_test']}

Overnight market moves:
{market_summary}

Generate the morning brief as a JSON object with exactly these four fields:
{{
  "headline": "One crisp sentence: the single most important market development from the last 24 hours, as it relates to Indian HNI portfolios.",
  "portfolio_impact": "2-3 sentences on how these specific moves affect this portfolio. Name the assets. Use INR figures where helpful. Be concrete and quantitative.",
  "talking_point": "One confident sentence the advisor can use to open the morning client call. If a client name is provided, use it naturally.",
  "risk_flag": "One sentence on a specific risk worth watching today. If markets are calm and nothing warrants attention, write exactly: No immediate flags."
}}
"""


def _call_bedrock(system: str, user: str) -> tuple[str, dict]:
    """Invoke Claude on AWS Bedrock. Returns (text, usage)."""
    import boto3
    from botocore.exceptions import NoCredentialsError, NoRegionError

    try:
        client = boto3.client("bedrock-runtime", region_name=AWS_REGION)
    except NoRegionError:
        raise RuntimeError(
            "AWS region not configured. Set AWS_REGION in your .env or run 'aws configure'."
        )

    body = json.dumps({
        "anthropic_version": "bedrock-2023-05-31",
        "max_tokens": 700,
        "temperature": 0.3,
        "system": system,
        "messages": [{"role": "user", "content": user}],
    })

    try:
        resp = client.invoke_model(
            modelId=BEDROCK_MODEL,
            body=body,
            contentType="application/json",
            accept="application/json",
        )
    except NoCredentialsError:
        raise RuntimeError(
            "AWS credentials not found. Set AWS_ACCESS_KEY_ID + AWS_SECRET_ACCESS_KEY "
            "in your .env file, or run 'aws configure'."
        )

    data = json.loads(resp["body"].read())
    return data["content"][0]["text"], data.get("usage", {})


def _call_groq(system: str, user: str) -> tuple[str, dict]:
    """Invoke a Groq-hosted model as fallback. Returns (text, usage)."""
    import requests as req
    if not GROQ_API_KEY:
        raise RuntimeError(
            "GROQ_API_KEY is not set. Add it to your .env file. "
            "Get a free key at https://console.groq.com"
        )
    resp = req.post(
        GROQ_API_URL,
        headers={
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "model": GROQ_MODEL,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user",   "content": user},
            ],
            "temperature": 0.3,
            "max_tokens": 700,
        },
        timeout=30,
    )
    resp.raise_for_status()
    data     = resp.json()
    raw_usage = data.get("usage", {})
    return (
        data["choices"][0]["message"]["content"],
        {
            "input_tokens":  raw_usage.get("prompt_tokens", 0),
            "output_tokens": raw_usage.get("completion_tokens", 0),
        },
    )


def _parse_json_response(raw: str) -> dict:
    """Parse JSON from an LLM response, tolerating markdown fences."""
    cleaned = re.sub(r"^```(?:json)?\s*\n?", "", raw.strip())
    cleaned = re.sub(r"\n?```\s*$", "", cleaned).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass
    match = re.search(r"\{[\s\S]*\}", cleaned)
    if match:
        return json.loads(match.group())
    raise ValueError(f"Could not parse LLM response as JSON.\nRaw:\n{raw}")


def generate_brief(
    portfolio: dict,
    risk: dict,
    market_summary: str,
    client_name: str,
    provider: str = "bedrock",
) -> tuple[dict, dict]:
    """
    Call the LLM and return (parsed_brief, usage_dict).
    Raises RuntimeError on provider failure, ValueError on parse failure.
    """
    today       = datetime.now(IST).strftime("%A, %d %B %Y")
    user_prompt = _build_user_prompt(portfolio, risk, market_summary, client_name, today)
    model_label = BEDROCK_MODEL if provider == "bedrock" else GROQ_MODEL
    log.info("Generating brief  |  provider=%s  model=%s", provider, model_label)

    if provider == "bedrock":
        raw, usage = _call_bedrock(_SYSTEM_PROMPT, user_prompt)
    else:
        raw, usage = _call_groq(_SYSTEM_PROMPT, user_prompt)

    return _parse_json_response(raw), usage


# ---------------------------------------------------------------------------
# Display
# ---------------------------------------------------------------------------

_W   = 68
_DIV = "=" * _W


def _wrap(text: str, indent: int = 4, color: str = "") -> None:
    pad = " " * indent
    for line in textwrap.wrap(text, width=_W - indent):
        suffix = RESET if color else ""
        print(f"{pad}{color}{line}{suffix}")


def print_brief(
    brief: dict,
    portfolio: dict,
    prices: list,
    risk: dict,
    usage: dict,
    provider: str,
    client_name: str,
) -> None:
    total      = portfolio["total_value_inr"]
    expenses   = portfolio["monthly_expenses_inr"]
    now        = datetime.now(IST).strftime("%A, %d %B %Y  |  %H:%M IST")
    post_crash = format_inr(risk["post_crash_value"])
    runway     = (
        f"{risk['runway_months']:.0f}"
        if risk["runway_months"] != float("inf") else "unlimited"
    )
    ruin_color = GREEN if risk["ruin_test"] == "PASS" else RED

    print(f"\n{BOLD}{_DIV}{RESET}")
    print(f"{BOLD}  MORNING BRIEF  —  Timecell Wealth Intelligence{RESET}")
    print(f"{BOLD}{_DIV}{RESET}")
    print(f"  {DIM}{now}{RESET}")

    if client_name:
        print(f"  Client    : {BOLD}{client_name}{RESET}")

    print(f"  Portfolio : {BOLD}{format_inr(total)}{RESET}  |  "
          f"Expenses: INR {expenses:,.0f}/mo")
    print(f"  Worst-case: runway {BOLD}{runway} mo{RESET}  |  "
          f"post-crash {post_crash}  |  "
          f"ruin test {ruin_color}{BOLD}{risk['ruin_test']}{RESET}")

    # ── Market snapshot ─────────────────────────────────────────────────────
    print(f"\n{BOLD}  Overnight Market Snapshot{RESET}")
    print(f"  {'-' * (_W - 4)}")
    if prices:
        for p in prices:
            if p.change_pct is None:
                print(f"  {p.name:<10}  {p.price:>14,.2f} {p.currency}")
            else:
                color  = GREEN if p.change_pct >= 0 else RED
                arrow  = "▲" if p.change_pct >= 0 else "▼"
                change = f"{color}{arrow} {abs(p.change_pct):.2f}%{RESET}"
                print(f"  {p.name:<10}  {p.price:>14,.2f}  {p.currency:<10} {change}")
    else:
        print(f"  {DIM}(no live data — run with internet access){RESET}")

    # ── AI sections ─────────────────────────────────────────────────────────
    print(f"\n{BOLD}  Headline{RESET}")
    _wrap(brief.get("headline", "—"))

    print(f"\n{BOLD}  Portfolio Impact{RESET}")
    _wrap(brief.get("portfolio_impact", "—"))

    print(f"\n{BOLD}  {CYAN}Talking Point  (open with this){RESET}")
    _wrap(brief.get("talking_point", "—"), color=CYAN)

    risk_flag  = brief.get("risk_flag", "No immediate flags.")
    flag_color = YELLOW if "No immediate" not in risk_flag else DIM
    print(f"\n{BOLD}  Risk Flag{RESET}")
    _wrap(risk_flag, color=flag_color)

    # ── Footer ───────────────────────────────────────────────────────────────
    in_tok  = usage.get("input_tokens", 0)
    out_tok = usage.get("output_tokens", 0)
    model   = BEDROCK_MODEL if provider == "bedrock" else GROQ_MODEL
    print(f"\n  {DIM}{model}  |  {in_tok} in / {out_tok} out tokens{RESET}")
    print(f"{BOLD}{_DIV}{RESET}\n")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Morning Brief — AI Daily Portfolio Intelligence for Timecell",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "examples:\n"
            "  python morning_brief.py\n"
            "  python morning_brief.py --portfolio client.json\n"
            "  python morning_brief.py --client 'Mr. Mehta' --portfolio client.json\n"
            "  python morning_brief.py --provider groq\n"
            "  python morning_brief.py --no-cache\n"
        ),
    )
    p.add_argument(
        "--portfolio", "-p",
        metavar="FILE",
        help="Path to a portfolio JSON file. Uses built-in example if omitted.",
    )
    p.add_argument(
        "--client", "-c",
        metavar="NAME",
        default="",
        help="Client name for a personalised talking point (e.g. 'Mr. Mehta').",
    )
    p.add_argument(
        "--provider",
        choices=["bedrock", "groq"],
        default="bedrock",
        help="LLM provider to use (default: bedrock).",
    )
    p.add_argument(
        "--no-cache",
        action="store_true",
        help="Bypass the Task 02 market-data cache and fetch fresh prices.",
    )
    return p


def main() -> None:
    args = build_parser().parse_args()

    # 1. Load portfolio
    if args.portfolio:
        try:
            with open(args.portfolio) as f:
                portfolio = json.load(f)
        except FileNotFoundError:
            log.error("Portfolio file not found: %s", args.portfolio)
            sys.exit(1)
        except json.JSONDecodeError as e:
            log.error("Invalid JSON in portfolio file: %s", e)
            sys.exit(1)
    else:
        log.info("No --portfolio provided. Using built-in example.")
        portfolio = _EXAMPLE_PORTFOLIO

    # 2. Fetch live market data for portfolio assets
    asset_names = get_fetchable_assets(portfolio)
    prices: list = []
    if asset_names:
        log.info("Fetching live prices: %s", ", ".join(asset_names))
        prices, fetch_errors = fetch_all(asset_names, use_cache=not args.no_cache)
        for err in fetch_errors:
            log.warning("Market data: %s", err)
    else:
        log.warning(
            "None of the portfolio assets are in the market catalog — "
            "brief will be generated without live price data."
        )

    # 3. Risk analysis (Task 01)
    try:
        risk = get_risk_summary(portfolio)
    except ValueError as e:
        log.error("Portfolio validation failed: %s", e)
        sys.exit(1)

    # 4. Generate AI brief (Task 03 pattern)
    market_summary = summarise_market_moves(prices)
    try:
        brief, usage = generate_brief(
            portfolio,
            risk,
            market_summary,
            client_name=args.client,
            provider=args.provider,
        )
    except (RuntimeError, ValueError) as e:
        log.error("Brief generation failed: %s", e)
        sys.exit(1)

    # 5. Display
    print_brief(brief, portfolio, prices, risk, usage, args.provider, args.client)


if __name__ == "__main__":
    main()
