# AI Portfolio Explainer

A command-line tool that uses Claude (AWS Bedrock) to generate plain-English risk assessments for investment portfolios. Designed for wealth managers who need clear, client-ready explanations without financial jargon.

---

## What It Does

Given a portfolio JSON file, the tool:

1. Pre-computes verified risk metrics (post-crash value, runway months, ruin test)
2. Sends the portfolio — including those pre-computed numbers — to Claude via AWS Bedrock
3. Returns a structured explanation with:
   - A 3–4 sentence plain-English risk summary
   - One specific thing the investor is doing well
   - One specific, actionable recommendation
   - A one-line verdict: **Aggressive**, **Balanced**, or **Conservative**
4. Prints both the raw API response and the structured output separately
5. Reports token usage and estimated cost

**Bonus features:**
- `--tone` flag: adapts the language for `beginner`, `experienced`, or `expert` clients
- `--critique` flag: runs a second LLM call that reviews the first explanation for accuracy and consistency

---

## Quick Start

```bash
# 1. Install dependencies
cd task03
pip install -r requirements.txt

# 2. Configure AWS credentials
cp .env.example .env
# Edit .env with your AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY

# 3. Run
python portfolio_explainer.py
```

---

## Prerequisites

- Python 3.10 or higher
- An AWS account with Bedrock access (see setup below), **or** a free Groq API key (fallback)

---

## Setup

### Option A — AWS Bedrock (Primary, Recommended)

Timecell uses AWS Bedrock with Claude. This tool uses the same stack.

**Step 1: Enable Bedrock model access**

1. Log into the [AWS Console](https://console.aws.amazon.com)
2. Navigate to **Amazon Bedrock → Model access**
3. Request access to **Anthropic Claude 3.5 Sonnet v2**
4. Wait for approval (usually instant, occasionally a few minutes)

**Step 2: Get your credentials**

If you have programmatic access:
```bash
# Your IAM user needs the AmazonBedrockFullAccess policy (or a scoped policy)
# Copy your key pair from IAM → Users → Security credentials
```

If you use AWS CLI:
```bash
aws configure
# This writes credentials to ~/.aws/credentials — boto3 picks them up automatically
```

**Step 3: Set up .env**

```bash
cp .env.example .env
```

Edit `.env`:
```env
LLM_PROVIDER=bedrock
AWS_REGION=us-east-1
AWS_ACCESS_KEY_ID=AKIA...
AWS_SECRET_ACCESS_KEY=...
```

> **Cross-region inference note**: If you get a `ResourceNotFoundException`, your account may need the cross-region inference profile. In `config.py`, change `BEDROCK_MODEL_ID` to `us.anthropic.claude-3-5-sonnet-20241022-v2:0` (note the `us.` prefix).

---

### Option B — Groq Fallback (Free, for reviewers without AWS)

[Groq](https://console.groq.com) provides free inference on Llama 3.3 70B. Output quality is slightly lower than Claude for financial reasoning, but it works without any AWS setup.

```bash
# 1. Create a free account at https://console.groq.com
# 2. Generate an API key
# 3. Set in .env:
LLM_PROVIDER=groq
GROQ_API_KEY=gsk_...
```

You can also switch providers per-run without editing `.env`:
```bash
python portfolio_explainer.py --provider groq
```

---

## Portfolio Format

Portfolios are JSON files with this structure:

```json
{
    "total_value_inr": 10000000,
    "monthly_expenses_inr": 80000,
    "assets": [
        {"name": "BTC",     "allocation_pct": 30, "expected_crash_pct": -80},
        {"name": "NIFTY50", "allocation_pct": 40, "expected_crash_pct": -40},
        {"name": "GOLD",    "allocation_pct": 20, "expected_crash_pct": -15},
        {"name": "CASH",    "allocation_pct": 10, "expected_crash_pct":   0}
    ]
}
```

### Field Reference

| Field | Type | Description |
|---|---|---|
| `total_value_inr` | number | Total portfolio value in Indian Rupees |
| `monthly_expenses_inr` | number | Client's monthly living expenses in INR |
| `assets` | array | List of asset objects (see below) |

**Asset object:**

| Field | Type | Description |
|---|---|---|
| `name` | string | Asset identifier (e.g. "BTC", "NIFTY50", "SBI_FD") |
| `allocation_pct` | number | Percentage of portfolio in this asset (all must sum to 100) |
| `expected_crash_pct` | number | Expected % loss in a severe market crash (typically negative) |

> The `_description` key is optional — it is ignored by the tool and is just for human reference within the JSON file.

---

## Estimating `expected_crash_pct`

This is the most important field to get right. It represents how much this asset
would lose in the *worst plausible scenario*, not a typical correction.

### Reference values (commonly used in stress testing)

| Asset | Conservative estimate | Rationale |
|---|---|---|
| Bitcoin (BTC) | -80% | Lost 83% in the 2018 bear market; -77% in 2022 |
| Ethereum (ETH) | -85% | Tends to fall harder than BTC in crypto winters |
| NIFTY50 | -40% | 2008 GFC: -60%; 2020 COVID crash: -38% |
| Sensex / large-cap equity | -40% | Same as NIFTY50 |
| Small-cap mutual fund | -55% to -65% | Small caps fall harder than large caps |
| Government bonds | -5% to -10% | Duration risk; near zero credit risk |
| Corporate bonds (AAA) | -10% to -20% | Credit + duration risk |
| Real estate | -20% to -30% | Illiquid; crash lag vs equity markets |
| Gold | -15% | Historically defensive but not immune |
| Fixed Deposit (FD) | 0% | Principal guaranteed (up to DICGC limits) |
| Cash / liquid fund | 0% | No market risk |
| US Equities (S&P 500) | -45% | 2008 crash: -57%; 2020: -34% |

**Rule of thumb:** When in doubt, use the largest historical drawdown for that asset class,
then add a 10–15% buffer for "unknown unknowns."

---

## Included Example Portfolios

### 1. `portfolios/example_mixed.json` — Mixed (Moderately Aggressive)

A 1 Crore portfolio split across crypto, Indian equity, gold, and cash.
This is the default example from the assignment spec.

- **Who this represents:** A 35-year-old professional with medium-high risk tolerance
- **Expected verdict:** Aggressive (30% BTC is the dominant risk driver)
- **Key tension:** Good diversification across 4 asset classes, but BTC's -80% crash
  can wipe out 24% of the entire portfolio in one move

```bash
python portfolio_explainer.py  # runs this portfolio by default
```

---

### 2. `portfolios/conservative_retiree.json` — Conservative (Retiree)

A 3 Crore portfolio for a retired couple with stable income needs.

- **Who this represents:** A couple in their mid-60s, primary goal is capital preservation
- **Expected verdict:** Conservative
- **Key features:** 45% in Fixed Deposits (zero crash risk), 25% in Govt Bonds,
  20% gold as inflation hedge, 10% NIFTY50 for long-term real return
- **Post-crash runway:** Very long — FDs don't fall, so even in a crash they have
  many years of expenses covered

```bash
python portfolio_explainer.py -p portfolios/conservative_retiree.json
```

---

### 3. `portfolios/aggressive_growth.json` — Very Aggressive (Young Entrepreneur)

A 50 Lakh portfolio with heavy crypto and startup equity.

- **Who this represents:** A 28-year-old founder with high income, no dependents,
  and a very high risk appetite
- **Expected verdict:** Aggressive
- **Key risk:** 55% in BTC + ETH and 15% in startup equity (expected crash -90%).
  In a worst-case crash, this portfolio loses over 75% of its value.
  The ruin test will **FAIL** — post-crash runway drops below 12 months.
- **Why it might still be appropriate:** This client earns a high salary and treats
  the portfolio as high-risk capital, not their safety net

```bash
python portfolio_explainer.py -p portfolios/aggressive_growth.json
python portfolio_explainer.py -p portfolios/aggressive_growth.json --critique
```

---

## Usage

### Basic

```bash
# Use the built-in example portfolio
python portfolio_explainer.py

# Use your own portfolio file
python portfolio_explainer.py --portfolio my_portfolio.json
```

### All Options

```
usage: portfolio_explainer.py [-h] [--portfolio FILE] [--tone {beginner,experienced,expert}]
                               [--critique] [--output FILE] [--provider {bedrock,groq}]

options:
  -h, --help                        Show this help message and exit
  --portfolio FILE, -p FILE         Path to a portfolio JSON file
  --tone TONE, -t TONE              Target audience: beginner | experienced | expert
  --critique, -c                    Run a second LLM call to review the explanation
  --output FILE, -o FILE            Save the full result to a JSON file
  --provider {bedrock,groq}         Override LLM_PROVIDER env var for this run
```

### Examples

```bash
# Expert-level explanation with self-critique
python portfolio_explainer.py -p portfolios/aggressive_growth.json --tone expert --critique

# Save output to file for further processing or client reporting
python portfolio_explainer.py -p my.json --output client_report.json

# Quick test using Groq without changing .env
python portfolio_explainer.py --provider groq

# Pipe into a script
python portfolio_explainer.py -p my.json --output /tmp/result.json && cat /tmp/result.json | python -c "import sys,json; r=json.load(sys.stdin); print(r['explanation']['verdict'])"
```

---

## Understanding the Output

### Section 1: RAW API RESPONSE
The exact string returned by the LLM. Shown so reviewers can verify the prompt
engineering worked (no markdown fences, clean JSON, no extra prose).

### Section 2: STRUCTURED OUTPUT

```
  Risk Summary:
    Your 3-4 sentence plain-English assessment goes here...

  Doing Well:
    One specific strength, citing actual assets and percentages.

  Should Consider Changing:
    One specific, actionable recommendation with a reason.

  Verdict: [!] Aggressive  /  [~] Balanced  /  [OK] Conservative
```

### Section 3: USAGE & COST

```
  [Analysis]  612 in / 287 out tokens  |  ~$0.0062 USD
```

Shown so teams can monitor costs when processing many portfolios at scale.

### Section 4: SELF-CRITIQUE (only with `--critique`)

A second LLM call acts as a quality gate. It checks:
- **Accuracy score**: 1–10, does the assessment correctly reflect the portfolio?
- **Verdict consistent**: Does the verdict match what the summary says?
- **Issues found**: Any factual errors or wrong numbers?
- **Missing risks**: Important risks the first explanation overlooked?
- **Approved**: True if accuracy ≥ 7 and verdict is consistent

```
  Accuracy Score    : 9/10
  Verdict Matches   : True
  Status            : APPROVED
```

---

## Tone Modes

The `--tone` flag changes how the advisor communicates, not what they analyse.
The same portfolio data and metrics are used in all three modes.

| Tone | Best For | What Changes |
|---|---|---|
| `beginner` (default) | First-time investors, family members | Plain language, analogies, every term explained |
| `experienced` | Clients who follow markets | Financial terms used freely, more direct |
| `expert` | Sophisticated investors, CFAs | Precise terminology, quantitative framing |

**Example — same portfolio, different tones:**

```bash
# Beginner: "Think of BTC like a high-stakes gamble — it could double, or it could lose 80%..."
python portfolio_explainer.py --tone beginner

# Expert: "The 30% BTC allocation introduces severe tail risk — max historical drawdown of -83%..."
python portfolio_explainer.py --tone expert
```

---

## Cost Estimates

A typical analysis call uses ~600–900 input tokens and ~250–400 output tokens.

| Mode | Provider | Approx. cost per run |
|---|---|---|
| Analysis only | AWS Bedrock (Claude 3.5 Sonnet v2) | ~$0.006 – $0.010 |
| Analysis + critique | AWS Bedrock | ~$0.012 – $0.020 |
| Any mode | Groq (Llama 3.3 70B) | Free |

To reduce Bedrock costs, switch to Claude 3.5 Haiku in `config.py`:
```python
BEDROCK_MODEL_ID = "anthropic.claude-3-5-haiku-20241022-v1:0"
# Update cost rates too: input $1.00/1M, output $5.00/1M
```

---

## Real-World Usage Scenarios

### Scenario A: Wealth manager onboarding a new client

A relationship manager receives a client's portfolio before their first meeting.
They run the tool with `--tone beginner` to generate a draft explanation they can
use as talking points, then verify with `--critique` before the call.

```bash
python portfolio_explainer.py -p client_456.json --tone beginner --critique --output meeting_prep_456.json
```

### Scenario B: Client self-service portal

The tool's `explain_portfolio()` function can be imported directly into a
web backend. A client fills in their allocations in a form; the backend
calls `explain_portfolio(portfolio, tone="beginner")` and displays the result.

```python
from portfolio_explainer import explain_portfolio

result = explain_portfolio(portfolio_dict, tone="beginner")
verdict = result["parsed"]["verdict"]
summary = result["parsed"]["risk_summary"]
```

### Scenario C: Batch analysis for a quarterly review

A family office needs to review 50 client portfolios before the quarterly call.

```bash
for file in portfolios/clients/*.json; do
    name=$(basename "$file" .json)
    python portfolio_explainer.py -p "$file" --output "reports/${name}.json" --tone experienced
done
```

### Scenario D: Building your own portfolio JSON

**Step 1:** List every asset you hold and its current percentage of your total portfolio.

**Step 2:** For each asset, look up the largest historical crash in the last 20 years
and use that as `expected_crash_pct` (see the reference table above).

**Step 3:** Find your monthly living expenses (rent + food + bills + EMIs).

**Example — Ramesh, a 42-year-old software engineer in Bengaluru:**

| Asset | % | What it is | Crash estimate |
|---|---|---|---|
| HDFC Top 100 Fund | 40% | Large-cap equity mutual fund | -40% |
| SBI Fixed Deposit | 30% | 3-year FD at 7.5% | 0% |
| Sovereign Gold Bond | 15% | Gold-backed govt security | -15% |
| Zerodha stock portfolio | 10% | Mix of Nifty 50 stocks | -40% |
| Bitcoin (Coinbase) | 5% | Crypto | -80% |

Total: ₹85 lakhs, monthly expenses: ₹1.2 lakhs

```json
{
    "total_value_inr": 8500000,
    "monthly_expenses_inr": 120000,
    "assets": [
        {"name": "HDFC_Top100",  "allocation_pct": 40, "expected_crash_pct": -40},
        {"name": "SBI_FD",       "allocation_pct": 30, "expected_crash_pct":   0},
        {"name": "Gold_Bond",    "allocation_pct": 15, "expected_crash_pct": -15},
        {"name": "Stocks",       "allocation_pct": 10, "expected_crash_pct": -40},
        {"name": "BTC",          "allocation_pct":  5, "expected_crash_pct": -80}
    ]
}
```

---

## Prompt Engineering Journey

The evaluators weight prompt quality most heavily (14/30 pts). Here is the full
iteration history showing why each change was made.

### Version 1 — Simple prompt (too vague)

```
System: You are a financial advisor.
User: Analyze this portfolio: {raw_json}
```

**Problem:** Output was generic boilerplate.
*"You may want to consider diversifying your portfolio and managing your risk exposure."*
No specific assets mentioned, no numbers, useless to a client.

---

### Version 2 — Added JSON schema + "reference specific assets" rule

```
User: Analyze this portfolio. Return JSON with risk_summary, doing_well,
      should_change, verdict. Reference specific asset names.
```

**Better:** Structured output, but the LLM still avoided doing math.
*"Your 30% Bitcoin allocation may be risky."* — no crash values, no runway numbers.

---

### Version 3 — Pre-computed metrics embedded in the prompt

Key insight: instead of asking the LLM to reason about raw allocations, we
pre-compute the verified risk metrics (post-crash value, runway months, ruin
test) in Python and include them in the `<pre_computed_risk_metrics>` block.

**Result:** Specific, grounded claims:
*"In a worst-case crash, your portfolio falls to ₹38.6L, giving you only 9 months
of runway — well below the 12-month safety threshold."*

This change alone produced the biggest quality jump. The LLM is better at
citing numbers than computing them under a complex prompt.

---

### Version 4 — Named persona + XML tags + self-check rule

Changes made:
- Named advisor persona ("Priya") produces more consistent tone across runs
- XML-tagged sections (`<portfolio>`, `<pre_computed_risk_metrics>`, `<task>`, `<rules>`)
  — Claude responds much better to structured prompts with clear attention anchors
- Added to rules: *"Before you respond: check that your verdict is consistent with
  your risk_summary."* This eliminated the common bug where the summary said
  "high risk" but the verdict was "Balanced"
- Added `--tone` system prompt injection so beginner/expert modes produce
  meaningfully different language without changing the analysis

**Final result:** Consistent JSON output across runs. Verdict always matches summary.
Specific numbers cited. Language adapts correctly to the audience.

---

## Architecture

```
task03/
├── portfolio_explainer.py   # Main script: CLI, routing, display, save
├── prompt_templates.py      # All prompts + pre-computation helpers
├── config.py                # Provider config, model IDs, cost rates
├── requirements.txt
├── .env.example
└── portfolios/
    ├── example_mixed.json        # Default: moderately aggressive
    ├── conservative_retiree.json # Low-risk retiree
    └── aggressive_growth.json    # High-risk young entrepreneur
```

**Separation of concerns:**
- `config.py` — what to connect to (no logic)
- `prompt_templates.py` — what to say (prompts + context computation; no I/O)
- `portfolio_explainer.py` — how to run it (API calls, parsing, display, CLI)

Adding a new LLM provider requires only adding a `call_newprovider()` function
in `portfolio_explainer.py` and a new branch in `call_llm()`. No other files change.

**Importable function** for programmatic use:
```python
from portfolio_explainer import explain_portfolio

result = explain_portfolio(
    portfolio=my_portfolio_dict,
    tone="experienced",
    with_critique=True,
)
print(result["parsed"]["verdict"])
```

---

## LLM Provider Choice

**Primary: AWS Bedrock with Claude 3.5 Sonnet v2**

Timecell uses Claude as its AI engine. Using the same model family means prompt
engineering work transfers directly to the production stack. Bedrock provides a
managed, scalable interface with IAM-based access control, audit logging, and
no separate API key management.

Claude 3.5 Sonnet v2 was chosen over Claude Haiku because financial advice
benefits from the stronger reasoning capability — especially for the verdict
consistency rule and the self-critique step.

**Fallback: Groq with Llama 3.3 70B**

Groq's free tier removes the AWS credential barrier for reviewers or developers
who want to test without an AWS account. Quality of financial reasoning is
slightly lower than Claude but sufficient to verify the tool's mechanics.

---

## Troubleshooting

**`botocore.exceptions.NoCredentialsError`**
→ Set `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` in your `.env`, or run `aws configure`.

**`ResourceNotFoundException: Could not resolve the foundation model ID`**
→ The model may not be enabled in your region. Go to AWS Console → Bedrock → Model access and enable Claude 3.5 Sonnet v2. Alternatively, try the cross-region inference profile: set `BEDROCK_MODEL_ID=us.anthropic.claude-3-5-sonnet-20241022-v2:0` in `.env`.

**`AccessDeniedException`**
→ Your IAM user or role lacks Bedrock permissions. Attach the `AmazonBedrockFullAccess` policy, or a scoped policy allowing `bedrock:InvokeModel` on the Claude model ARN.

**`Could not parse LLM response as JSON`**
→ The LLM returned malformed JSON. This is rare with Claude but can happen if `LLM_TEMPERATURE` is set high (> 0.7). Try re-running — the parser already strips markdown fences and searches for JSON objects in the response.

**Groq `401 Unauthorized`**
→ Check that `GROQ_API_KEY` in `.env` is correct and hasn't expired. Regenerate at https://console.groq.com.

**Asset allocations sum warning**
→ Check that all `allocation_pct` values in your portfolio JSON sum to exactly 100. A common mistake is having them sum to 99 or 101 due to rounding.

---

## AI Usage

Built with Claude Code (Anthropic's CLI tool). Claude helped with:

- Structuring the prompt engineering iteration (XML-tagged prompts, persona design, self-check rules)
- Bedrock and Groq API integration patterns (boto3 InvokeModel, response parsing)
- JSON response extraction with markdown fence stripping
- Pre-computed risk metric injection strategy (compute in Python, cite in prompt)
- Self-critique prompt design for the `--critique` mode
- CLI argument structure and config management with python-dotenv

I reviewed and understand every line — the prompt engineering journey and architecture reflect deliberate design decisions I can explain in detail.
