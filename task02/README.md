# Task 02 -- Live Market Data Fetch

## What it does

A Python CLI tool that fetches real-time prices for wealth-relevant assets from free public APIs and displays them in a formatted, grouped terminal table.

**30+ assets across 7 categories:**

| Category        | Assets                                              |
|-----------------|-----------------------------------------------------|
| Crypto          | BTC, ETH, SOL, XRP, BNB, ADA, DOGE, AVAX           |
| Indian Indices  | NIFTY50, SENSEX, BANKNIFTY                          |
| US Indices      | SP500, NASDAQ, DOW                                  |
| Commodities     | GOLD (INR/g), SILVER (INR/g), CRUDE (USD)           |
| Indian Stocks   | RELIANCE, TCS, INFY, HDFCBANK, ITC                  |
| US Stocks       | AAPL, MSFT, GOOGL, AMZN, TSLA, NVDA                |
| Forex           | USDINR, EURUSD, GBPUSD                             |

## How to run

```bash
pip install -r requirements.txt
python market_fetch.py
```

## CLI reference

```bash
# Basics
python market_fetch.py                              # your defaults (or BTC, NIFTY50, GOLD)
python market_fetch.py --assets BTC ETH SOL         # explicit selection
python market_fetch.py --country IN                  # India preset (7 assets)
python market_fetch.py --format json                 # JSON output

# Slicing
python market_fetch.py --country IN --head 3         # first 3 from India preset
python market_fetch.py --country GL --tail 2         # last 2 from Global preset

# Display
python market_fetch.py --group                       # force grouped-by-type view
python market_fetch.py --no-cache                    # bypass 60s file cache

# Configuration
python market_fetch.py --list                        # browse full catalog
python market_fetch.py --set-default BTC NIFTY50 GOLD RELIANCE
python market_fetch.py --clear-default               # revert to built-in fallback
```

**Country presets:**
| Code | Country | Assets |
|------|---------|--------|
| `IN` | India   | NIFTY50, SENSEX, BANKNIFTY, GOLD, BTC, RELIANCE, USDINR |
| `US` | US      | SP500, NASDAQ, DOW, GOLD, BTC, AAPL, TSLA |
| `GB` | UK      | SP500, GOLD, BTC, ETH, GBPUSD |
| `GL` | Global  | BTC, ETH, SP500, NIFTY50, GOLD, CRUDE, EURUSD |

## Project structure

```
task02/
    market_fetch.py     # entry point -- CLI parsing and main()
    models.py           # AssetPrice dataclass
    assets.py           # asset catalog, type groupings, country presets
    config.py           # constants, user config persistence, file cache
    fetchers.py         # API fetchers, retry logic, concurrent orchestrator
    formatters.py       # table (flat + grouped), JSON, and catalog display
    requirements.txt    # yfinance, requests
    .gitignore          # ignores cache + config files
```

Each file has a single responsibility. Adding a new asset is one line in `assets.py`; adding a new output format is one function in `formatters.py`.

## Approach

### API choices
- **CoinGecko** for crypto: truly free (no API key), returns 24h change data, reliable for low-frequency calls.
- **Yahoo Finance** (via yfinance) for everything else: free, covers Indian markets (`.NS` suffixed), US markets, commodities, and forex.

### Gold/Silver price conversion
The expected output shows gold in `INR/g`. Yahoo Finance provides gold futures (`GC=F`) in USD per troy ounce. The script:
1. Fetches the metal price in USD/oz
2. Fetches the live USD/INR rate from `INR=X`
3. Converts: `price_inr_per_gram = (price_usd / 31.1035) * usd_inr_rate`

This is domain-relevant -- Indian HNI clients think about gold in grams, not troy ounces.

### Key design decisions

1. **Concurrent fetching**: All API calls run in parallel via `ThreadPoolExecutor` (capped at 8 workers). Fetching 7 assets takes ~3s instead of ~15s sequential.

2. **Asset catalog with types**: Every asset knows its category. Tables auto-group when >4 assets are shown, or when `--group` is passed explicitly.

3. **Three layers of defaults**: CLI `--assets` overrides `--country` presets, which override saved user defaults (`--set-default`), which override the built-in fallback (`BTC, NIFTY50, GOLD`).

4. **`--head N` / `--tail N`**: Slice any preset to control how many assets you see. Useful for quick checks or dashboards.

5. **File-based cache (60s TTL)**: Repeated runs within 60 seconds serve cached data. Prevents rate limiting during development/testing.

6. **Retry with specific exception handling**: Each fetch retries up to 2 times with a 2-second delay. Exception cascade: `ConnectionError` > `Timeout` > `HTTPError` > `KeyError/IndexError` > `Exception`.

7. **5-day history window**: `ticker.history(period="5d")` handles weekends and holidays -- always returns the last available trading day's close.

### AI usage

Built with Claude Code (Anthropic's CLI tool). Claude helped with:
- Structuring the concurrent fetching and asset registry patterns
- Gold price conversion logic (USD/oz to INR/g via live USDINR rate)
- ANSI color handling for terminal table alignment
- Designing the config persistence and CLI argument structure

I reviewed and understand every line -- the architecture reflects production patterns I'd use in a real data pipeline.
