# Task 01 — Portfolio Risk Calculator

A modular Python package that computes key risk metrics for a wealth management portfolio, designed for the Timecell.ai internship assessment.

## Quick Start

```bash
# Run with the built-in example portfolio
python main.py

# Run with your own portfolio JSON
python main.py --portfolio sample_portfolio.json

# Single scenario
python main.py --scenario worst

# Machine-readable output
python main.py --json
```

## What It Computes

Given a portfolio with assets, total value, and monthly expenses, the calculator returns:

| Metric | Description |
|---|---|
| `post_crash_value` | Total portfolio value after applying each asset's expected crash |
| `runway_months` | How many months of expenses the post-crash value covers |
| `ruin_test` | `PASS` if runway > 12 months, `FAIL` otherwise |
| `largest_risk_asset` | Asset with the highest `allocation × |crash magnitude|` |
| `concentration_warning` | `True` if any single asset exceeds 40% allocation |

### Example (from the assignment)

```
Portfolio: ₹1 Cr | Monthly expenses: ₹80,000

BTC (30%, -80% crash)  → ₹6,00,000
NIFTY50 (40%, -40%)    → ₹24,00,000
GOLD (20%, -15%)       → ₹17,00,000
CASH (10%, 0%)         → ₹10,00,000

Post-crash value: ₹57,00,000
Runway: 71.25 months → PASS
Largest risk: BTC (score: 2400)
Concentration: OK (no asset > 40%)
```

## Bonus Features

1. **Moderate crash scenario** — pass `--scenario moderate` for a 50% severity crash, or `--scenario both` to see worst and moderate side-by-side with a comparison table.

2. **CLI bar chart** — visual allocation breakdown using Unicode block characters, no external libraries.

3. **Per-asset breakdown table** — shows pre-crash value, post-crash value, and loss for each asset in Indian numbering format (lakhs / crores).

## Project Structure

```
task01/
├── main.py                       # CLI entry point
├── portfolio_risk/               # Main package
│   ├── __init__.py               #   Public API re-exports
│   ├── constants.py              #   Thresholds & type aliases
│   ├── models.py                 #   Asset, Portfolio dataclasses
│   ├── validation.py             #   Input validation logic
│   ├── calculator.py             #   Core risk-metric computation
│   └── display.py                #   Terminal formatting & charts
├── tests/                        # Test suite
│   ├── conftest.py               #   Shared fixtures
│   ├── test_calculator.py        #   Core metrics, edge cases, scenarios
│   ├── test_models.py            #   Asset & Portfolio dataclass tests
│   ├── test_validation.py        #   Validation errors, warnings, boundaries
│   └── test_display.py           #   Format & print smoke tests
├── sample_portfolio.json         # Example input for CLI
├── requirements.txt              # pytest
└── README.md
```

### Why this structure?

Each file has a single responsibility:

| File | Responsibility | Depends on |
|---|---|---|
| `constants.py` | Business-rule thresholds | Nothing |
| `models.py` | Data definitions (`Asset`, `Portfolio`) | Nothing |
| `validation.py` | Input validation | `models` |
| `calculator.py` | Pure computation | `models`, `validation`, `constants` |
| `display.py` | Terminal output | `models`, `calculator` |
| `main.py` | CLI wiring | `portfolio_risk` (the package) |

The dependency flow is strictly one-directional — no circular imports. Computation is pure (no I/O); display is presentation-only (no business logic).

## Design Decisions

- **Computation is pure.** `calculator.py` has no print statements, no logging. All display logic lives in `display.py`. This makes the core logic easy to test and reuse.

- **Dataclasses for type safety.** `Asset` and `Portfolio` replace raw dicts internally, with `from_dict()` constructors that validate the assignment's input format and give helpful error messages.

- **Warn, don't normalize.** If allocations don't sum to 100%, the calculator warns but still computes. Silently normalizing would hide data entry errors from the user.

- **Strict > 40% for concentration.** The assignment says "> 40%", so exactly 40% does NOT trigger a warning. The NIFTY50 example at 40% is the boundary test.

- **Runway kept as float.** Not floored or rounded until display. Callers decide how to present it.

- **Python floats, not Decimal.** Sufficient for this use case. In production with large INR amounts, `decimal.Decimal` would avoid floating-point drift.

- **Named constants.** `CONCENTRATION_THRESHOLD_PCT = 40` and `RUIN_THRESHOLD_MONTHS = 12` live in `constants.py` so the business rules are easy to find and change.

## Edge Cases Handled

| Case | Behaviour |
|---|---|
| Empty assets list | post_crash = 0, runway = 0, ruin = FAIL, largest = None |
| Zero monthly expenses | runway = inf, ruin = PASS |
| 100% cash portfolio | post_crash = total_value, concentration = True |
| Exactly 12 months runway | ruin = FAIL (strict >) |
| Allocations != 100% | Warning logged, computation proceeds |
| Negative allocation | ValueError raised |
| Invalid scenario string | ValueError raised |
| Zero value + zero expenses + empty assets | post_crash = 0, runway = inf |

## Running Tests

```bash
pip install pytest
python -m pytest tests/ -v
```

52 tests across 12 test classes, split into 4 focused test files:

- **test_calculator.py** — example portfolio verification, 7 edge cases, scenario modes, asset breakdown
- **test_models.py** — Asset properties, Portfolio.from_dict() parsing
- **test_validation.py** — hard errors, soft warnings, concentration boundary
- **test_display.py** — INR formatting, print function smoke tests

## How I Used AI

I used Claude to help plan the module structure and think through edge cases (particularly the zero-expenses/empty-assets combo and the concentration threshold boundary). Claude helped me reason about whether `largest_risk_asset` should be scenario-dependent or a fixed portfolio property — I concluded it's a portfolio property since the assignment defines it as `allocation × crash magnitude` without reference to severity.

I also used Claude to refactor the initial monolithic implementation into the current multi-file package structure, ensuring the dependency graph stays one-directional and each module has a single clear responsibility.

I manually verified every calculation against the hand-computed values in the assignment spec. The test suite includes exact numeric assertions (e.g., post_crash = 5,700,000.0, runway = 71.25) that I computed by hand before writing any code.
