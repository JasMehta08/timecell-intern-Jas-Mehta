"""
Task 03: AI-Powered Portfolio Explainer
Timecell.ai Internship Assessment

Sends a portfolio to Claude (AWS Bedrock) and produces a plain-English
risk explanation structured for non-expert clients.

Usage:
    python portfolio_explainer.py                          # built-in example
    python portfolio_explainer.py --portfolio my.json
    python portfolio_explainer.py --tone expert --critique
    python portfolio_explainer.py --portfolio my.json --output result.json
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import sys
import textwrap
import time

import boto3
import requests
from botocore.exceptions import NoCredentialsError, NoRegionError

import config
from prompt_templates import (
    compute_prompt_context,
    get_analysis_prompt,
    get_critique_prompt,
    get_critique_system_prompt,
    get_system_prompt,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Portfolio validation
# ---------------------------------------------------------------------------

_REQUIRED_PORTFOLIO_KEYS = ("total_value_inr", "monthly_expenses_inr", "assets")
_REQUIRED_ASSET_KEYS = ("name", "allocation_pct", "expected_crash_pct")


def validate_portfolio(portfolio: dict) -> None:
    """
    Validate portfolio structure and data ranges.
    Raises ValueError with a descriptive message on any problem.
    """
    for key in _REQUIRED_PORTFOLIO_KEYS:
        if key not in portfolio:
            raise ValueError(f"Portfolio is missing required field: '{key}'")

    if not isinstance(portfolio["assets"], list) or len(portfolio["assets"]) == 0:
        raise ValueError("Portfolio 'assets' must be a non-empty list.")

    for i, asset in enumerate(portfolio["assets"]):
        for key in _REQUIRED_ASSET_KEYS:
            if key not in asset:
                raise ValueError(f"Asset at index {i} is missing field: '{key}'")
        if asset["allocation_pct"] < 0:
            raise ValueError(
                f"Asset '{asset['name']}' has negative allocation_pct: {asset['allocation_pct']}"
            )

    total_alloc = sum(a["allocation_pct"] for a in portfolio["assets"])
    if abs(total_alloc - 100.0) > 0.5:
        logger.warning(
            "Asset allocations sum to %.1f%% (expected 100%%). "
            "Results may not reflect the actual portfolio composition.",
            total_alloc,
        )

    if portfolio["total_value_inr"] <= 0:
        raise ValueError("total_value_inr must be a positive number.")


# ---------------------------------------------------------------------------
# Usage / cost tracking
# ---------------------------------------------------------------------------

def compute_cost(usage: dict, provider: str) -> str:
    """Return a human-readable cost-estimate string from a usage dict."""
    rates = config.COST_RATES.get(provider, config.COST_RATES["bedrock"])
    input_tokens = usage.get("input_tokens", 0)
    output_tokens = usage.get("output_tokens", 0)
    cost_usd = (
        input_tokens / 1_000_000 * rates["input_per_1m"]
        + output_tokens / 1_000_000 * rates["output_per_1m"]
    )
    cost_str = f"${cost_usd:.4f} USD" if cost_usd > 0 else "free (Groq)"
    return f"{input_tokens} in / {output_tokens} out tokens  |  ~{cost_str}"


# ---------------------------------------------------------------------------
# LLM providers
# ---------------------------------------------------------------------------

def call_bedrock(system_prompt: str, user_prompt: str) -> tuple[str, dict]:
    """
    Invoke Claude on AWS Bedrock using the Messages API.

    Returns:
        (raw_text, usage_dict) where usage_dict has 'input_tokens' and
        'output_tokens' keys.

    Raises:
        RuntimeError with a human-readable message on auth or API failure.
    """
    try:
        client = boto3.client("bedrock-runtime", region_name=config.AWS_REGION)
    except NoRegionError:
        raise RuntimeError(
            "AWS region not configured. Set AWS_REGION in your .env file or "
            "run 'aws configure'."
        )

    body = json.dumps({
        "anthropic_version": "bedrock-2023-05-31",
        "max_tokens": config.MAX_TOKENS,
        "temperature": config.TEMPERATURE,
        "system": system_prompt,
        "messages": [{"role": "user", "content": user_prompt}],
    })

    try:
        response = client.invoke_model(
            modelId=config.BEDROCK_MODEL_ID,
            body=body,
            contentType="application/json",
            accept="application/json",
        )
    except NoCredentialsError:
        raise RuntimeError(
            "AWS credentials not found. Set AWS_ACCESS_KEY_ID and "
            "AWS_SECRET_ACCESS_KEY in your .env file, or run 'aws configure'."
        )

    response_body = json.loads(response["body"].read())
    text = response_body["content"][0]["text"]
    usage = response_body.get("usage", {})
    return text, usage


def call_groq(system_prompt: str, user_prompt: str) -> tuple[str, dict]:
    """
    Invoke a Groq-hosted model as a fallback provider.

    Returns:
        (raw_text, usage_dict) normalised to the same keys as Bedrock.

    Raises:
        RuntimeError if GROQ_API_KEY is missing or the API call fails.
    """
    if not config.GROQ_API_KEY:
        raise RuntimeError(
            "GROQ_API_KEY is not set. Add it to your .env file. "
            "Get a free key at https://console.groq.com"
        )

    headers = {
        "Authorization": f"Bearer {config.GROQ_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": config.GROQ_MODEL_ID,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": config.TEMPERATURE,
        "max_tokens": config.MAX_TOKENS,
    }

    response = requests.post(
        config.GROQ_API_URL, headers=headers, json=payload, timeout=30
    )
    response.raise_for_status()
    data = response.json()
    text = data["choices"][0]["message"]["content"]

    # Normalise Groq usage keys to match Bedrock's convention
    raw_usage = data.get("usage", {})
    usage = {
        "input_tokens": raw_usage.get("prompt_tokens", 0),
        "output_tokens": raw_usage.get("completion_tokens", 0),
    }
    return text, usage


def call_llm(system_prompt: str, user_prompt: str) -> tuple[str, dict]:
    """
    Route to the configured provider and return (raw_text, usage_dict).

    Raises RuntimeError with a descriptive message on failure.
    """
    provider = config.LLM_PROVIDER
    model = config.BEDROCK_MODEL_ID if provider == "bedrock" else config.GROQ_MODEL_ID
    logger.info("Calling %s  |  model: %s", provider, model)

    try:
        if provider == "bedrock":
            return call_bedrock(system_prompt, user_prompt)
        elif provider == "groq":
            return call_groq(system_prompt, user_prompt)
        else:
            raise ValueError(
                f"Unknown LLM_PROVIDER: {provider!r}. "
                "Set LLM_PROVIDER=bedrock or LLM_PROVIDER=groq in .env"
            )
    except RuntimeError:
        raise
    except Exception as e:
        logger.error("LLM call failed (%s): %s", provider, e)
        raise RuntimeError(f"LLM call to {provider} failed: {e}") from e


# ---------------------------------------------------------------------------
# Response parsing
# ---------------------------------------------------------------------------

def parse_llm_response(raw_response: str) -> dict:
    """
    Parse JSON from an LLM response, tolerating common quirks:
    - Markdown code fences (```json ... ```)
    - Explanatory prose before or after the JSON object
    """
    cleaned = raw_response.strip()

    # Strip markdown fences
    cleaned = re.sub(r"^```(?:json)?\s*\n?", "", cleaned)
    cleaned = re.sub(r"\n?```\s*$", "", cleaned)
    cleaned = cleaned.strip()

    # Direct parse
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    # Fallback: find the outermost JSON object in the text
    match = re.search(r"\{[\s\S]*\}", cleaned)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass

    raise ValueError(
        "Could not parse LLM response as JSON.\n"
        f"Raw response:\n{raw_response}"
    )


def validate_explanation(parsed: dict) -> None:
    """Raise ValueError if required explanation keys are missing."""
    required = {"risk_summary", "doing_well", "should_change", "verdict"}
    missing = required - set(parsed.keys())
    if missing:
        raise ValueError(f"LLM response is missing required keys: {missing}")

    valid_verdicts = {"Aggressive", "Balanced", "Conservative"}
    if parsed["verdict"] not in valid_verdicts:
        logger.warning(
            "Unexpected verdict '%s'. Expected one of %s. Accepting but noting the anomaly.",
            parsed["verdict"],
            valid_verdicts,
        )


# ---------------------------------------------------------------------------
# Terminal display helpers
# ---------------------------------------------------------------------------

_WIDTH = 64
_DIV = "=" * _WIDTH


def _section_header(title: str) -> str:
    return f"\n{_DIV}\n  {title}\n{_DIV}"


def print_raw_response(raw: str) -> None:
    print(_section_header("RAW API RESPONSE"))
    print(raw)


def print_structured_output(parsed: dict) -> None:
    print(_section_header("STRUCTURED OUTPUT"))

    indent = "    "
    wrap_width = _WIDTH - len(indent)

    print("\n  Risk Summary:")
    for line in textwrap.wrap(parsed["risk_summary"], width=wrap_width):
        print(f"{indent}{line}")

    print("\n  Doing Well:")
    for line in textwrap.wrap(parsed["doing_well"], width=wrap_width):
        print(f"{indent}{line}")

    print("\n  Should Consider Changing:")
    for line in textwrap.wrap(parsed["should_change"], width=wrap_width):
        print(f"{indent}{line}")

    verdict = parsed["verdict"]
    markers = {
        "Aggressive": "  [!] Aggressive",
        "Balanced": "  [~] Balanced",
        "Conservative": "  [OK] Conservative",
    }
    print(f"\n  Verdict: {markers.get(verdict, verdict)}")
    print()


def print_critique(critique: dict) -> None:
    print(_section_header("SELF-CRITIQUE  (Second LLM Call)"))
    score = critique.get("accuracy_score", "N/A")
    approved = critique.get("approved", False)
    consistent = critique.get("verdict_consistent", "N/A")

    print(f"\n  Accuracy Score    : {score}/10")
    print(f"  Verdict Matches   : {consistent}")
    print(f"  Status            : {'APPROVED' if approved else 'NEEDS REVISION'}")

    for label, key in [
        ("Issues Found", "issues_found"),
        ("Missing Risks", "missing_risks"),
        ("Suggested Improvements", "suggested_improvements"),
    ]:
        items = critique.get(key, [])
        if items:
            print(f"\n  {label}:")
            for item in items:
                for line in textwrap.wrap(item, width=_WIDTH - 6):
                    print(f"    - {line}")
        else:
            print(f"\n  {label}: None")
    print()


def print_usage(usage: dict, provider: str, label: str = "") -> None:
    prefix = f"  [{label}]  " if label else "  "
    print(f"{prefix}{compute_cost(usage, provider)}")


# ---------------------------------------------------------------------------
# Core logic
# ---------------------------------------------------------------------------

def explain_portfolio(
    portfolio: dict,
    tone: str = "beginner",
    with_critique: bool = False,
) -> dict:
    """
    Generate an AI-powered risk explanation for a portfolio.

    Args:
        portfolio: Dict with 'total_value_inr', 'monthly_expenses_inr', 'assets'.
        tone: Target audience — "beginner", "experienced", or "expert".
        with_critique: If True, run a second LLM call to review the first.

    Returns:
        Dict containing 'raw_response', 'parsed', 'usage', and optionally
        'critique', 'critique_raw', 'critique_usage'.

    Raises:
        ValueError: If the portfolio structure is invalid.
        RuntimeError: If the LLM call fails.
    """
    validate_portfolio(portfolio)

    context = compute_prompt_context(portfolio)
    system_prompt = get_system_prompt(tone)
    user_prompt = get_analysis_prompt(portfolio, context)

    logger.info("Generating explanation  |  tone=%s  provider=%s", tone, config.LLM_PROVIDER)
    raw_response, usage = call_llm(system_prompt, user_prompt)
    parsed = parse_llm_response(raw_response)
    validate_explanation(parsed)

    result: dict = {
        "raw_response": raw_response,
        "parsed": parsed,
        "usage": usage,
        "context": context,
    }

    if with_critique:
        logger.info("Running self-critique  |  second LLM call...")
        time.sleep(0.5)  # brief pause to avoid back-to-back rate-limit issues
        crit_system = get_critique_system_prompt()
        crit_user = get_critique_prompt(parsed, portfolio, context)
        raw_critique, crit_usage = call_llm(crit_system, crit_user)
        try:
            parsed_critique = parse_llm_response(raw_critique)
        except ValueError:
            parsed_critique = {
                "error": "Could not parse critique response",
                "raw": raw_critique,
            }
        result["critique"] = parsed_critique
        result["critique_raw"] = raw_critique
        result["critique_usage"] = crit_usage

    return result


# ---------------------------------------------------------------------------
# CLI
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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="AI-Powered Portfolio Risk Explainer — Timecell.ai",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "examples:\n"
            "  python portfolio_explainer.py\n"
            "  python portfolio_explainer.py -p portfolios/conservative_retiree.json\n"
            "  python portfolio_explainer.py -p my.json --tone expert --critique\n"
            "  python portfolio_explainer.py -p my.json -o result.json\n"
            "  LLM_PROVIDER=groq python portfolio_explainer.py\n"
        ),
    )
    parser.add_argument(
        "--portfolio", "-p",
        metavar="FILE",
        help="Path to a portfolio JSON file. See portfolios/ for examples.",
    )
    parser.add_argument(
        "--tone", "-t",
        choices=["beginner", "experienced", "expert"],
        default="beginner",
        help="Target audience for the explanation (default: beginner).",
    )
    parser.add_argument(
        "--critique", "-c",
        action="store_true",
        help="Run a second LLM call to review the explanation for accuracy.",
    )
    parser.add_argument(
        "--output", "-o",
        metavar="FILE",
        help="Save the full result as a JSON file.",
    )
    parser.add_argument(
        "--provider",
        choices=["bedrock", "groq"],
        help="Override the LLM_PROVIDER env var for this run.",
    )
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    if args.provider:
        config.LLM_PROVIDER = args.provider

    # --- Load portfolio ---
    if args.portfolio:
        try:
            with open(args.portfolio) as f:
                portfolio = json.load(f)
        except FileNotFoundError:
            logger.error("Portfolio file not found: %s", args.portfolio)
            sys.exit(1)
        except json.JSONDecodeError as e:
            logger.error("Invalid JSON in portfolio file: %s", e)
            sys.exit(1)
    else:
        logger.info("No --portfolio provided. Using built-in example portfolio.")
        portfolio = _EXAMPLE_PORTFOLIO

    # --- Run ---
    try:
        result = explain_portfolio(portfolio, tone=args.tone, with_critique=args.critique)
    except (ValueError, RuntimeError) as e:
        logger.error("%s", e)
        sys.exit(1)

    # --- Display ---
    print_raw_response(result["raw_response"])
    print_structured_output(result["parsed"])

    print(_section_header("USAGE & COST"))
    print_usage(result["usage"], config.LLM_PROVIDER, "Analysis")

    if "critique" in result:
        print_critique(result["critique"])
        if result.get("critique_usage"):
            print_usage(result["critique_usage"], config.LLM_PROVIDER, "Critique")

    print()

    # --- Optionally save to JSON ---
    if args.output:
        save_data = {
            "provider": config.LLM_PROVIDER,
            "model": (
                config.BEDROCK_MODEL_ID
                if config.LLM_PROVIDER == "bedrock"
                else config.GROQ_MODEL_ID
            ),
            "tone": args.tone,
            "portfolio": portfolio,
            "explanation": result["parsed"],
            "usage": result["usage"],
        }
        if "critique" in result:
            save_data["critique"] = result["critique"]
            save_data["critique_usage"] = result.get("critique_usage", {})
        with open(args.output, "w") as f:
            json.dump(save_data, f, indent=2)
        logger.info("Full result saved to: %s", args.output)


if __name__ == "__main__":
    main()
