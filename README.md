# Timecell.ai — Summer Internship 2025 Technical Assessment

**Candidate:** Jas Mehta

Four progressively integrated Python tools for wealth management — from risk computation to AI-powered client intelligence.

---

## Tasks at a Glance

| Task | Name | What It Does | Key Tech |
|------|------|-------------|----------|
| **01** | [Portfolio Risk Calculator](task01/) | Computes post-crash value, runway months, ruin test, concentration warnings | Python dataclasses, pure functions, pytest (52 tests) |
| **02** | [Live Market Data Fetch](task02/) | Fetches real-time prices for 30+ assets across 7 categories | CoinGecko API, Yahoo Finance, ThreadPoolExecutor |
| **03** | [AI Portfolio Explainer](task03/) | Generates plain-English risk assessments using Claude | AWS Bedrock, prompt engineering (XML-tagged), self-critique |
| **04** | [Morning Brief](task04/) | Daily intelligence brief combining Tasks 01-03 into one workflow | Cross-task integration, personalised talking points |

### How They Connect

```
Task 01 (Risk Engine)  ──┐
                         ├──▶  Task 04 (Morning Brief)
Task 02 (Market Data)  ──┤        Orchestrates all three into
                         │        a single daily workflow
Task 03 (AI Pattern)   ──┘
```

Task 04 imports Task 01's `compute_risk_metrics()` and Task 02's `fetch_all()` directly, then uses the same Bedrock/Groq LLM pattern from Task 03 to generate the brief. No logic is duplicated.

---

## Quick Start

### Prerequisites

- Python 3.10+
- `pip` for dependency management
- (Tasks 03 & 04) AWS account with Bedrock access **or** free Groq API key

### Install all dependencies

```bash
# From the repo root — install everything at once
pip install pytest yfinance requests boto3 python-dotenv
```

Or install per-task:

```bash
cd task01 && pip install -r requirements.txt
cd task02 && pip install -r requirements.txt
cd task03 && pip install -r requirements.txt
cd task04 && pip install -r requirements.txt
```

### Run each task

```bash
# Task 01 — Portfolio Risk Calculator
cd task01
python main.py                                    # both scenarios, example portfolio
python main.py --portfolio sample_portfolio.json   # explicit file
python main.py --scenario worst                    # single scenario
python main.py --json                              # machine-readable output

# Task 02 — Live Market Data
cd task02
python market_fetch.py                             # default assets (BTC, NIFTY50, GOLD)
python market_fetch.py --country IN                # Indian market preset
python market_fetch.py --assets BTC ETH SOL        # explicit selection
python market_fetch.py --list                      # browse full 30+ asset catalog

# Task 03 — AI Portfolio Explainer  (needs AWS or Groq credentials in .env)
cd task03
cp .env.example .env                               # then fill in credentials
python portfolio_explainer.py                      # default portfolio
python portfolio_explainer.py --tone expert --critique

# Task 04 — Morning Brief  (needs AWS or Groq credentials in .env)
cd task04
cp .env.example .env                               # then fill in credentials
python morning_brief.py                            # default portfolio
python morning_brief.py --client "Mr. Mehta"       # personalised talking point
```

---

## Repository Structure

```
timecell-intern-Jas-Mehta/
├── README.md                          # This file
├── .gitignore
│
├── task01/                            # Portfolio Risk Calculator
│   ├── main.py                        #   CLI entry point
│   ├── portfolio_risk/                #   Core package (6 modules)
│   │   ├── __init__.py                #     Public API
│   │   ├── constants.py               #     Thresholds
│   │   ├── models.py                  #     Asset, Portfolio dataclasses
│   │   ├── validation.py              #     Input validation
│   │   ├── calculator.py              #     Pure computation
│   │   └── display.py                 #     Terminal formatting
│   ├── tests/                         #   52 tests across 4 files
│   │   ├── conftest.py
│   │   ├── test_calculator.py
│   │   ├── test_models.py
│   │   ├── test_validation.py
│   │   └── test_display.py
│   ├── sample_portfolio.json
│   └── requirements.txt
│
├── task02/                            # Live Market Data Fetch
│   ├── market_fetch.py                #   CLI entry point
│   ├── models.py                      #   AssetPrice dataclass
│   ├── assets.py                      #   30+ asset catalog, presets
│   ├── config.py                      #   Constants, cache, ANSI colors
│   ├── fetchers.py                    #   API fetchers, retry, concurrency
│   ├── formatters.py                  #   Table, JSON, catalog display
│   └── requirements.txt
│
├── task03/                            # AI Portfolio Explainer
│   ├── portfolio_explainer.py         #   CLI + LLM integration
│   ├── prompt_templates.py            #   All prompts (separated from API logic)
│   ├── config.py                      #   Provider settings, model IDs
│   ├── portfolios/                    #   3 example portfolios
│   │   ├── example_mixed.json
│   │   ├── conservative_retiree.json
│   │   └── aggressive_growth.json
│   ├── .env.example
│   └── requirements.txt
│
└── task04/                            # Morning Brief
    ├── morning_brief.py               #   Orchestrator (imports task01 + task02)
    ├── .env.example
    └── requirements.txt
```

---

## Design Principles

1. **Separation of concerns.** Each file has one job. Computation is pure (no I/O); display is presentation-only. Adding a new asset to Task 02 is one line in `assets.py`.

2. **One-directional dependencies.** No circular imports. `constants → models → validation → calculator → display → main.py`.

3. **Progressive integration.** Each task builds on the previous one. Task 04 doesn't duplicate logic — it imports and orchestrates.

4. **Warn, don't silently fix.** If allocations don't sum to 100%, the calculator warns but computes. If an asset isn't in the market catalog, the brief still runs with risk metrics alone.

5. **Indian wealth context.** Gold in INR/g (not USD/oz), Indian numbering format (lakhs/crores), NIFTY50 and SENSEX as first-class assets, HNI-focused language in AI outputs.

---

## AI Usage Disclosure

All four tasks were built with **Claude Code** (Anthropic's CLI tool). Specific contributions are documented in each task's README under "AI Usage" / "How I Used AI". In summary:

- **Task 01:** Module structure planning, edge case reasoning, monolithic-to-package refactor
- **Task 02:** Concurrent fetching patterns, gold price conversion (USD/oz → INR/g), ANSI alignment
- **Task 03:** Prompt engineering iteration, Bedrock/Groq integration, self-critique design
- **Task 04:** Cross-task integration architecture, morning brief prompt design

I reviewed, tested, and understand every line of code. All numerical assertions were hand-verified against the assignment specification.
