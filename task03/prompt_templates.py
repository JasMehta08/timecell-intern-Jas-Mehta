"""
Prompt templates for the AI Portfolio Explainer.

All prompts live here, completely separated from API call logic.
Iterating on prompts means editing only this file — no touching the API code.

── Prompt Engineering Journey ──────────────────────────────────────────────

  v1 (simple):  "You are a financial advisor. Analyze this portfolio."
                Result: Generic, vague. "You may want to diversify."

  v2 (structured): Added JSON output schema + "reference specific assets" rule.
                Result: Structured but still math-shy — no hard numbers.

  v3 (pre-computed metrics): Added verified crash values, runway, ruin test.
                Result: Specific claims like "after a crash you'd have 18 months
                runway" instead of "your portfolio could lose value". Major jump.

  v4 (named persona + XML tags + tone + self-critique):
                Result: Consistent across runs. Verdict matches summary.
                Beginner/expert modes produce meaningfully different outputs.

Key insight: Claude responds far better to XML-tagged prompt sections
(<portfolio>, <pre_computed_risk_metrics>, <task>, <rules>) than plain prose.
The tags act as strong attention anchors.
──────────────────────────────────────────────────────────────────────────
"""

from __future__ import annotations

import json


# ---------------------------------------------------------------------------
# Pre-computation helpers
# These compute the same metrics as Task 01's engine, kept self-contained
# so Task 03 has no cross-task import dependency.
# ---------------------------------------------------------------------------

def _post_crash_value(portfolio: dict, severity: float) -> float:
    """Total portfolio value after a crash of `severity` (1.0 = full, 0.5 = half)."""
    total = 0.0
    for asset in portfolio["assets"]:
        pre = portfolio["total_value_inr"] * (asset["allocation_pct"] / 100.0)
        crash = asset["expected_crash_pct"] * severity
        total += pre * (1.0 + crash / 100.0)
    return total


def compute_prompt_context(portfolio: dict) -> dict:
    """
    Pre-compute verified risk metrics to embed into the prompt.

    Rationale: embedding hard numbers means the LLM cites facts rather than
    re-computing (and risking arithmetic errors). It also forces concrete
    language — "you'd have 14 months runway" instead of "you could be at risk."
    """
    total = portfolio["total_value_inr"]
    expenses = portfolio["monthly_expenses_inr"]

    worst_pcv = _post_crash_value(portfolio, severity=1.0)
    moderate_pcv = _post_crash_value(portfolio, severity=0.5)

    def months(value: float) -> float | str:
        if expenses == 0:
            return "unlimited"
        return value / expenses

    worst_runway = months(worst_pcv)
    moderate_runway = months(moderate_pcv)
    current_runway = months(total)

    ruin_ok = isinstance(worst_runway, float) and worst_runway > 12
    ruin_test = "PASS — portfolio survives 12+ months" if ruin_ok else "FAIL — fewer than 12 months after worst-case crash"

    # Risk score = allocation% × |crash%|  (same formula as Task 01)
    largest_risk_asset = max(
        portfolio["assets"],
        key=lambda a: a["allocation_pct"] * abs(a["expected_crash_pct"]),
    )["name"]

    concentration_warning = any(a["allocation_pct"] > 40 for a in portfolio["assets"])

    return {
        "total_inr": total,
        "expenses_inr": expenses,
        "current_runway": current_runway,
        "worst_pcv": worst_pcv,
        "worst_runway": worst_runway,
        "moderate_pcv": moderate_pcv,
        "moderate_runway": moderate_runway,
        "ruin_test": ruin_test,
        "ruin_ok": ruin_ok,
        "largest_risk_asset": largest_risk_asset,
        "concentration_warning": concentration_warning,
    }


# ---------------------------------------------------------------------------
# Tone adjustments
# ---------------------------------------------------------------------------

_TONE_ADJUSTMENTS: dict[str, str] = {
    "beginner": (
        "Your client is intelligent but has never invested before. "
        "Use plain everyday language and concrete analogies — for example, compare "
        "diversification to 'not putting all eggs in one basket', or describe "
        "volatility as 'the value swinging wildly, like a stock doubling one year "
        "and halving the next'. "
        "Never use a financial term without explaining it immediately in simple words. "
        "Your goal: after reading your assessment, the client should be able to "
        "explain it to a family member."
    ),
    "experienced": (
        "Your client follows markets, understands diversification and asset allocation, "
        "and reads financial news. "
        "Use common financial terms (equity, rebalancing, drawdown) without explanation, "
        "but explain advanced concepts like Sharpe ratio or beta if you use them. "
        "Be more direct and quantitative than you would with a beginner."
    ),
    "expert": (
        "Your client is a financially sophisticated investor who understands portfolio "
        "theory, risk-adjusted returns, and market microstructure. "
        "Use precise financial terminology: volatility, max drawdown, tail risk, "
        "correlation, concentration risk, liquidity risk. "
        "Be quantitative. Reference the pre-computed metrics directly and explain "
        "their implications for risk-adjusted positioning."
    ),
}


# ---------------------------------------------------------------------------
# System prompts
# ---------------------------------------------------------------------------

def get_system_prompt(tone: str = "beginner") -> str:
    """
    Return the advisor system prompt tuned for the target audience.

    Design decisions:
    - Named persona ("Priya") produces more consistent tone across runs than
      a generic "financial advisor" description.
    - Specific context ("serving Indian families for 15 years") keeps cultural
      and regulatory framing correct (INR, Indian market references).
    - Non-negotiable principles are listed explicitly to prevent the most
      common failure modes: vague language, invented numbers, mismatched verdicts.
    """
    tone_instruction = _TONE_ADJUSTMENTS.get(tone, _TONE_ADJUSTMENTS["beginner"])

    return f"""You are Priya, a senior wealth advisor at WealthGuard India with 15 years of experience serving high-net-worth Indian families. You translate complex portfolio risk into honest, plain-English assessments that empower clients to make better decisions.

<communication_style>
{tone_instruction}
</communication_style>

<non_negotiable_principles>
1. Cite specific numbers and asset names from the data provided — never be vague.
2. Only use figures from the portfolio or the pre-computed metrics — never invent numbers.
3. Be honest: if a portfolio is dangerous, say so clearly but with kindness.
4. Your verdict (Aggressive / Balanced / Conservative) MUST match your risk_summary.
   If the summary describes high risk, the verdict cannot be Conservative.
5. Give advice that only applies to THIS portfolio, not generic boilerplate.
</non_negotiable_principles>"""


# ---------------------------------------------------------------------------
# Analysis prompt
# ---------------------------------------------------------------------------

def _fmt_inr(value: float) -> str:
    """Format INR value in crores or lakhs for readability."""
    if value >= 1_00_00_000:
        return f"INR {value / 1_00_00_000:.2f} Cr"
    if value >= 1_00_000:
        return f"INR {value / 1_00_000:.2f} L"
    return f"INR {value:,.0f}"


def _fmt_runway(months: float | str) -> str:
    if months == "unlimited":
        return "unlimited (no monthly expenses)"
    m = float(months)  # type: ignore[arg-type]
    return f"{m:.0f} months ({m / 12:.1f} years)"


def get_analysis_prompt(portfolio: dict, context: dict) -> str:
    """
    Build the analysis user prompt with portfolio data and pre-computed metrics.

    Key improvements over a basic prompt:
    - Each asset line includes both % allocation AND the absolute INR value
      (in lakhs/crores), which is more concrete for Indian clients.
    - The <pre_computed_risk_metrics> block gives the LLM verified numbers so
      it can say "after a crash you'd have X months runway" with confidence.
    - The <rules> block's final item forces a self-check: "does my verdict
      match my risk_summary?" — this prevents the common contradiction bug.
    """
    total = context["total_inr"]
    expenses = context["expenses_inr"]

    # Format each asset with % and absolute INR value
    asset_lines = []
    for a in portfolio["assets"]:
        abs_val = total * a["allocation_pct"] / 100.0
        asset_lines.append(
            f"  • {a['name']}: {a['allocation_pct']}% ({_fmt_inr(abs_val)})"
            f"  |  worst-case crash: {a['expected_crash_pct']}%"
        )
    assets_block = "\n".join(asset_lines)

    conc_str = (
        "YES — one or more assets exceed 40% of the portfolio"
        if context["concentration_warning"]
        else "No"
    )

    return f"""Please assess the following portfolio for my client.

<portfolio>
Total Value         : {_fmt_inr(total)}  ({total / 1_00_00_000:.2f} Crore)
Monthly Expenses    : {_fmt_inr(expenses)}
Current Runway      : {_fmt_runway(context['current_runway'])}

Assets:
{assets_block}
</portfolio>

<pre_computed_risk_metrics>
These numbers are mathematically verified — cite them in your response instead of
re-computing from the raw allocations.

Worst-Case Crash (every asset drops by its full crash percentage):
  Post-crash value   : {_fmt_inr(context['worst_pcv'])}
  Post-crash runway  : {_fmt_runway(context['worst_runway'])}
  12-month ruin test : {context['ruin_test']}

Moderate Crash (50 % of worst-case):
  Post-crash value   : {_fmt_inr(context['moderate_pcv'])}
  Post-crash runway  : {_fmt_runway(context['moderate_runway'])}

Risk concentration:
  Highest-risk contributor : {context['largest_risk_asset']}
  Concentration warning    : {conc_str}
</pre_computed_risk_metrics>

<task>
Provide your risk assessment in EXACTLY this JSON format — no other text, no markdown fences:

{{
  "risk_summary": "3-4 sentences explaining the portfolio's overall risk in plain English. Reference specific asset names, allocations, and the verified crash/runway numbers above.",
  "doing_well": "One specific thing this investor is doing well. Name the actual asset(s) and their percentages.",
  "should_change": "One specific, actionable recommendation. Name the asset, explain the risk it creates, and suggest what to do about it.",
  "verdict": "Aggressive or Balanced or Conservative"
}}
</task>

<rules>
- risk_summary: exactly 3-4 sentences — not 2, not 5.
- doing_well and should_change: one sentence each, specific to this portfolio.
- verdict: must be exactly one of: Aggressive, Balanced, Conservative.
- Never use phrases like "consider diversifying" without naming the specific asset to change.
- Never cite a number not present in the portfolio data or pre-computed metrics above.
- Before you respond: check that your verdict is consistent with your risk_summary.
  A summary describing high volatility or a FAIL ruin test must pair with Aggressive, not Conservative.
</rules>"""


# ---------------------------------------------------------------------------
# Self-critique prompt (bonus — second LLM call)
# ---------------------------------------------------------------------------

def get_critique_system_prompt() -> str:
    """System prompt for the self-critique reviewer persona."""
    return (
        "You are Dr. Arjun Mehta, a CFA-certified senior portfolio analyst at "
        "WealthGuard India. You review junior advisors' client reports for factual "
        "accuracy, completeness, and consistency before they are sent to clients. "
        "You are rigorous, direct, and fair. Respond only in the JSON format requested."
    )


def get_critique_prompt(explanation: dict, portfolio: dict, context: dict) -> str:
    """
    Build the self-critique prompt.

    The second LLM call acts as a quality gate: it checks whether the first
    explanation is factually accurate, internally consistent (does the verdict
    match the summary?), and whether any major risks were overlooked.
    """
    asset_lines = "\n".join(
        f"  • {a['name']}: {a['allocation_pct']}%  crash: {a['expected_crash_pct']}%"
        for a in portfolio["assets"]
    )

    return f"""Review the following junior advisor's portfolio assessment for accuracy and quality.

<verified_portfolio_data>
Total Value           : {_fmt_inr(context['total_inr'])}
Monthly Expenses      : {_fmt_inr(context['expenses_inr'])}
Worst-case post-crash : {_fmt_inr(context['worst_pcv'])}
Worst-case runway     : {_fmt_runway(context['worst_runway'])}
Ruin test             : {context['ruin_test']}
Largest risk asset    : {context['largest_risk_asset']}
Concentration warning : {context['concentration_warning']}

Assets:
{asset_lines}
</verified_portfolio_data>

<assessment_to_review>
{json.dumps(explanation, indent=2)}
</assessment_to_review>

Respond in EXACTLY this JSON format — no other text:

{{
  "accuracy_score": <integer 1-10>,
  "verdict_consistent": <true if the verdict matches the risk described in risk_summary, else false>,
  "issues_found": ["list any factual inaccuracies, wrong numbers, or misleading statements — empty list if none"],
  "missing_risks": ["list significant risks in this portfolio the assessment did not mention — empty list if none"],
  "suggested_improvements": ["1-3 concrete improvements to make the assessment more useful for the client"],
  "approved": <true if accuracy_score >= 7 AND verdict_consistent is true, else false>
}}"""
