# Morning Brief — AI Daily Portfolio Intelligence

A command-line tool that wealth managers run each morning. It fetches overnight
market moves for every asset in the client's portfolio, computes a fresh risk
snapshot, and uses Claude via AWS Bedrock to generate a one-page intelligence
brief: the overnight headline, how it affects **this specific portfolio**, and a
ready-to-use talking point for the morning client call.

---

## Why This Exists

The most expensive resource at an Indian wealth management firm is the
relationship manager's time. Every morning, before a single client call, an RM
has to:

1. Check overnight markets across crypto, equities, and commodities
2. Figure out which moves actually matter for each client's specific mix
3. Decide what to say when the client asks "so, what happened last night?"

This takes 20–30 minutes per client — done manually, from memory, with no
guarantee of consistency. For a firm managing 50+ HNI families, that is hours of
billable advisor time spent on work that can be automated.

**Morning Brief solves all three steps in one command.**

Abstract percentages don't resonate with HNI clients. Saying _"your portfolio is
net positive this morning — the BTC strength more than covered the NIFTY softness,
and your 71-month runway is intact"_ builds trust in a way that a raw market data
table never will. The tool produces that sentence, personalised to the client, in
under 10 seconds.

---

## What It Does

Given a portfolio JSON file, the tool:

1. **Fetches live market prices** for every portfolio asset (reuses Task 02's
   concurrent market data engine — CoinGecko for crypto, Yahoo Finance for
   indices and commodities)
2. **Runs a fresh risk analysis** in worst-case crash mode (reuses Task 01's
   `compute_risk_metrics` — post-crash value, runway months, ruin test)
3. **Sends a structured context package** to Claude via AWS Bedrock containing:
   the market moves, the risk metrics, and the client's portfolio composition
4. **Generates four outputs:**
   - **Headline** — the single most important overnight development for Indian
     HNI portfolios
   - **Portfolio Impact** — exactly how those moves affect this client's
     specific holdings (with INR figures)
   - **Talking Point** — one confident sentence to open the morning call,
     addressed to the client by name if provided
   - **Risk Flag** — a specific risk to watch today, or a clean "No immediate
     flags" if markets are calm

---

## Quick Start

```bash
# 1. Install dependencies (already installed if you completed Tasks 02 and 03)
cd task04
pip install -r requirements.txt

# 2. Configure credentials
cp .env.example .env
# Edit .env with your AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY

# 3. Run with the built-in example portfolio
python morning_brief.py

# 4. Run with a client name for a personalised talking point
python morning_brief.py --client "Mr. Mehta"

# 5. Run with a custom portfolio
python morning_brief.py --portfolio ../task01/sample_portfolio.json --client "Mr. Sharma"
```

---

## Prerequisites

- Python 3.10 or higher
- Dependencies from Tasks 02 and 03 already installed (`yfinance`, `boto3`, `requests`, `python-dotenv`)
- An AWS account with Bedrock access enabled for Claude 3.5 Sonnet v2, **or** a free Groq API key

---

## Setup

### Option A — AWS Bedrock (Primary)

**Step 1: Enable Bedrock model access**

1. Log into the [AWS Console](https://console.aws.amazon.com)
2. Navigate to **Amazon Bedrock → Model access**
3. Request access to **Anthropic Claude 3.5 Sonnet v2**

**Step 2: Configure credentials**

```bash
cp .env.example .env
```

Edit `.env`:

```env
AWS_REGION=us-east-1
AWS_ACCESS_KEY_ID=AKIA...
AWS_SECRET_ACCESS_KEY=...
```

Alternatively, if you have the AWS CLI installed:

```bash
aws configure   # boto3 picks up ~/.aws/credentials automatically
```

> **Cross-region note**: If you see `ResourceNotFoundException`, try setting
> `BEDROCK_MODEL_ID=us.anthropic.claude-3-5-sonnet-20241022-v2:0` in `.env`
> (the `us.` prefix enables the cross-region inference profile).

---

### Option B — Groq Fallback (Free, no AWS needed)

```bash
# 1. Create a free account at https://console.groq.com
# 2. Generate an API key and add it to .env:
GROQ_API_KEY=gsk_...

# 3. Run with --provider groq
python morning_brief.py --provider groq
```

---

## CLI Reference

```
usage: morning_brief.py [-h] [--portfolio FILE] [--client NAME]
                         [--provider {bedrock,groq}] [--no-cache]

options:
  --portfolio FILE, -p FILE   Path to a portfolio JSON file (uses built-in
                               example if omitted)
  --client NAME, -c NAME      Client name for a personalised talking point
                               (e.g. "Mr. Mehta")
  --provider {bedrock,groq}   LLM provider to use (default: bedrock)
  --no-cache                  Bypass the Task 02 market-data cache and fetch
                               fresh prices
```

### Examples

```bash
# Default run — built-in example portfolio, no personalisation
python morning_brief.py

# Personalised brief for a named client
python morning_brief.py --client "Mrs. Kapoor"

# Custom portfolio + named client
python morning_brief.py --portfolio client_mehta.json --client "Mr. Mehta"

# Force fresh market data (bypass 60s cache)
python morning_brief.py --no-cache

# Use Groq if AWS isn't set up
python morning_brief.py --provider groq --client "Mr. Mehta"
```

---

## Portfolio Format

Same format used across all four tasks:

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

Asset names are matched against the Task 02 market catalog (31 assets including
`BTC`, `ETH`, `NIFTY50`, `SENSEX`, `GOLD`, `SILVER`, `RELIANCE`, `TCS`, `SP500`,
`USDINR`, etc.). Assets not in the catalog (e.g. `CASH`, `FD`) are excluded from
the live price fetch but are still included in the risk analysis.

---

## Understanding the Output

```
====================================================================
  MORNING BRIEF  —  Timecell Wealth Intelligence
====================================================================
  Friday, 02 May 2026  |  09:15 IST
  Client    : Mr. Mehta
  Portfolio : 1.00 Cr  |  Expenses: INR 80,000/mo
  Worst-case: runway 71 mo  |  post-crash 57.00 L  |  ruin test PASS

  Overnight Market Snapshot
  ----------------------------------------------------------------
  BTC           94,231.00  USD        ▲ 2.14%
  NIFTY50       22,187.00  INR        ▼ 0.73%
  GOLD           8,210.00  INR/g      ▲ 0.31%

  Headline
    Bitcoin surged 2.1% overnight on US jobs data while NIFTY futures
    point to a cautious open.

  Portfolio Impact
    Your 30% BTC allocation gained approximately INR 6.4L overnight.
    The 40% NIFTY50 leg faces a soft open — a potential INR 2.9L
    headwind. Gold's 0.3% rise provides a small positive offset.
    Net portfolio impact is modestly positive.

  Talking Point  (open with this)
    "Mr. Mehta, your portfolio is net positive this morning — BTC
    strength more than covered the NIFTY softness, and your 71-month
    runway remains comfortably intact."

  Risk Flag
    Watch BTC at the $95k resistance: a reversal at this level could
    erase today's gains given your 30% allocation.

  anthropic.claude-3-5-sonnet-20241022-v2:0  |  512 in / 198 out tokens
====================================================================
```

**Portfolio header** — live risk snapshot using Task 01's engine: post-crash
value, runway months, and ruin test (PASS = survives 12+ months post-crash).

**Market Snapshot** — live prices and 24h change for every portfolio asset that
has a market listing. Fetched concurrently via Task 02's engine.

**Headline** — the most important overnight development, framed for Indian HNI
context (not US-centric; references Sensex, crores, RBI where relevant).

**Portfolio Impact** — the section that saves the most time. The AI is explicitly
prompted to name assets, use INR figures, and be concrete — not produce generic
market commentary.

**Talking Point** — designed to be spoken verbatim (or near-verbatim) at the
start of the call. Personalised if `--client` is provided.

**Risk Flag** — actionable, asset-specific. Suppressed to "No immediate flags."
when markets are quiet so advisors are not trained to ignore it.

---

## How It Integrates Tasks 01–03

This tool was deliberately designed to act as a capstone that ties the prior
three tasks together. Rather than building something standalone, it shows how
each component fits into a real workflow.

| Component | Source | What it contributes |
|---|---|---|
| Risk engine | Task 01 `portfolio_risk.py` | `compute_risk_metrics()` — post-crash value, runway, ruin test, largest risk asset |
| Market data | Task 02 `market_fetch.py` | `fetch_all()` + `ASSET_REGISTRY` — live prices with 24h change, concurrent fetch, 60s cache |
| AI brief | Task 03 pattern | Same `boto3` / Bedrock call pattern, same `.env` config, same JSON parsing with fence stripping |

The `sys.path` injection (`sys.path.insert(0, "../task01")`) makes the intent
explicit: this is deliberate code reuse, not duplication. A production version of
this would publish the three modules as an internal package.

---

## Where This Could Go

These are extensions that would make Morning Brief significantly more powerful.
They are not implemented here — this section exists to show product thinking
about the roadmap.

---

### 1. Options Market Implied Volatility Layer (SSVI)

The most technically differentiated extension would be adding a real-time
implied volatility layer powered by an SSVI (Stochastic Volatility Inspired)
surface calibration.

**What SSVI gives you**

SSVI is a parameterised model for fitting an implied volatility surface across
strikes and maturities to live options market data. Once calibrated, it produces
an arbitrage-free surface that can answer questions like:

- _What is the market-implied probability of BTC falling more than 30% over the
  next 30 days?_
- _How does today's implied vol compare to its 90-day average? Is the options
  market pricing more or less fear than usual?_
- _What is the term structure of fear? Is the market more worried about next
  week or next quarter?_

For HNI clients, these are questions that matter — especially for portfolios
with large crypto or concentrated equity positions. A client holding 30% BTC
does not need to trade options to benefit from knowing whether the options
market is currently calm or pricing in significant downside.

**How it would work in Morning Brief**

```
  Implied Volatility Intelligence  (SSVI surface, calibrated daily)
  ----------------------------------------------------------------
  BTC 30d ATM IV :  68.4%   [90d avg: 71.2%]   CALM (below average)
  BTC 30d 80% put:  82.1%  ±3.4%               [market-implied P(drop>20%): ~12%]
  NIFTY 30d IV   :  14.2%   [90d avg: 16.8%]   CALM
```

The `±3.4%` is the **calibration residual** — the SSVI model's fit error at
that specific strike/maturity. A larger residual means the surface is less
liquid at that point and the estimate is less reliable. Surfacing this
uncertainty directly is important: it tells the advisor whether to rely on the
number or treat it as indicative.

**Data requirements**

This requires a live options data feed. For Indian equity (NIFTY options), NSE
provides end-of-day options chain data. For crypto, Deribit provides a free API
with live options prices. The SSVI calibration itself is a scipy `minimize` call
— computationally cheap once the data is clean.

> **Note:** This section describes market data derived from publicly traded
> options prices. It is not financial advice and does not constitute a
> recommendation to buy or sell any option or underlying asset.

---

### 2. Tax Alpha Calculator

Indian HNIs face a specific tax structure that creates systematic
opportunities to improve after-tax returns without changing the portfolio's
risk profile:

- **LTCG** (Long-Term Capital Gains): 12.5% on equity held > 1 year above INR 1.25L
- **STCG** (Short-Term Capital Gains): 20% on equity held < 1 year
- **Crypto**: Always taxed as STCG at 30% regardless of holding period
- **HNI surcharge**: Applies above INR 50L income, increasing the effective rate

A tax alpha module would scan the portfolio for positions where harvesting a
loss today offsets a gain elsewhere, compute the net INR saving, and present it
as a concrete number ("harvesting the NIFTY position now saves an estimated
INR 2.1L in this financial year"). This directly converts a Morning Brief
insight into a client action.

---

### 3. Historical Crisis Context

When markets make a significant move overnight, the Morning Brief could
automatically retrieve the closest historical analogue and add it to the
headline section:

_"Today's 2.1% BTC move is comparable in magnitude to the moves seen during
the early 2021 institutional adoption phase — not the crypto-winter type of
move. In the 2021 period, this kind of overnight surge was typically followed
by consolidation before continuing higher."_

This gives the advisor a richer context to share with clients beyond just the
raw percentage — and HNI clients who lived through 2008, Demonetization, and
COVID respond to historical framing.

---

## Architecture

```
task04/
├── morning_brief.py     # Single-file tool: imports, config, market, risk, AI, display, CLI
├── requirements.txt     # All deps (subset of task02 + task03 requirements)
├── .env.example
└── README.md
```

**Design principle: one file, no new abstractions.**

Tasks 01–03 already define the right modules (`portfolio_risk`, `market_fetch`,
Bedrock call pattern). Task 04's job is to orchestrate them into a workflow, not
to introduce another abstraction layer. A single well-structured file is the
right scope for a tool at this stage.

**Dependency flow:**

```
morning_brief.py
  ├── task01/portfolio_risk.py   (compute_risk_metrics, format_inr)
  ├── task02/market_fetch.py     (fetch_all, ASSET_REGISTRY)
  └── AWS Bedrock / Groq         (LLM call — same pattern as task03)
```

---

## Troubleshooting

**`NoCredentialsError: Unable to locate credentials`**
→ Set `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` in `.env`, or run `aws configure`.

**`ResourceNotFoundException: Could not resolve the foundation model ID`**
→ Enable Claude 3.5 Sonnet v2 in AWS Console → Bedrock → Model access. Or set
`BEDROCK_MODEL_ID=us.anthropic.claude-3-5-sonnet-20241022-v2:0` in `.env`.

**`AccessDeniedException`**
→ Attach `AmazonBedrockFullAccess` to your IAM user, or a scoped policy allowing
`bedrock:InvokeModel`.

**`Could not parse LLM response as JSON`**
→ Rare with Claude. The parser already strips markdown fences. Try re-running.

**Market fetch returns no data**
→ Check internet access and try `--no-cache`. If the asset name is non-standard
(e.g. `HDFC_TOP100`), it may not be in the Task 02 catalog — the brief will still
run using risk metrics alone.

**Groq `401 Unauthorized`**
→ Regenerate your API key at https://console.groq.com and update `.env`.

---

## AI Usage

Built with Claude Code (Anthropic's CLI tool). Claude helped with:

- Cross-task integration design (importing Task 01's risk engine and Task 02's market fetcher)
- Morning brief prompt engineering (structured context package, HNI-focused output sections)
- Bedrock/Groq provider abstraction and JSON response parsing
- Concurrent market data fetching for portfolio-specific assets
- CLI design and `.env` configuration management
- SSVI implied volatility extension concept (described in "Where This Could Go")

I reviewed and understand every line — the architecture deliberately reuses Tasks 01–03 as modules rather than duplicating logic.
