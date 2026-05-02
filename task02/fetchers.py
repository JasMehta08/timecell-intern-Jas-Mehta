"""
Data fetchers for each asset type and the concurrent orchestrator.

Fetcher responsibilities:
  - _fetch_crypto     : CoinGecko free API (no key)
  - _fetch_stock      : Yahoo Finance via yfinance
  - _fetch_usd_inr    : Forex rate for precious-metal conversion
  - _fetch_precious_metal_inr_per_gram : Gold/Silver in INR per gram
"""

from __future__ import annotations

import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from typing import Optional

import requests
import yfinance as yf

from models import AssetPrice
from assets import ASSET_REGISTRY
from config import (
    IST,
    COINGECKO_BASE,
    REQUEST_TIMEOUT,
    MAX_RETRIES,
    RETRY_DELAY,
    GRAMS_PER_TROY_OUNCE,
    CACHE_TTL_SECONDS,
    load_cache,
    save_cache,
    get_cached,
)

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Retry wrapper
# ---------------------------------------------------------------------------


def _retry(fn, *args, label: str = "") -> Optional[dict]:
    """Call *fn* up to MAX_RETRIES times with RETRY_DELAY between attempts."""
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            result = fn(*args)
            if result is not None:
                return result
            log.warning(
                "Attempt %d/%d returned no data for %s",
                attempt, MAX_RETRIES, label,
            )
        except requests.ConnectionError as exc:
            log.warning("Attempt %d/%d connection error for %s: %s", attempt, MAX_RETRIES, label, exc)
        except requests.Timeout as exc:
            log.warning("Attempt %d/%d timeout for %s: %s", attempt, MAX_RETRIES, label, exc)
        except requests.HTTPError as exc:
            log.warning("Attempt %d/%d HTTP error for %s: %s", attempt, MAX_RETRIES, label, exc)
        except (KeyError, IndexError) as exc:
            log.warning("Attempt %d/%d data parsing error for %s: %s", attempt, MAX_RETRIES, label, exc)
        except Exception as exc:
            log.warning("Attempt %d/%d unexpected error for %s: %s", attempt, MAX_RETRIES, label, exc)

        if attempt < MAX_RETRIES:
            time.sleep(RETRY_DELAY)

    log.error("All %d attempts failed for %s", MAX_RETRIES, label)
    return None


# ---------------------------------------------------------------------------
# Individual fetchers
# ---------------------------------------------------------------------------


def _fetch_crypto(coin_id: str, vs_currency: str = "usd") -> Optional[dict]:
    """Fetch crypto price + 24h change from CoinGecko."""
    resp = requests.get(
        f"{COINGECKO_BASE}/simple/price",
        params={
            "ids": coin_id,
            "vs_currencies": vs_currency,
            "include_24hr_change": "true",
            "include_last_updated_at": "true",
        },
        timeout=REQUEST_TIMEOUT,
    )
    resp.raise_for_status()
    data = resp.json()

    if coin_id not in data:
        return None

    coin = data[coin_id]
    ts = datetime.fromtimestamp(coin.get("last_updated_at", 0), tz=IST)

    return {
        "price": float(coin[vs_currency]),
        "change_pct": coin.get(f"{vs_currency}_24h_change"),
        "timestamp": ts.strftime("%Y-%m-%d %H:%M:%S IST"),
        "source": "CoinGecko",
    }


def _fetch_stock(ticker_symbol: str) -> Optional[dict]:
    """Fetch stock / index / commodity price from Yahoo Finance."""
    ticker = yf.Ticker(ticker_symbol)
    hist = ticker.history(period="5d")

    if hist.empty:
        return None

    latest = hist.iloc[-1]
    price = float(latest["Close"])

    change_pct = None
    if len(hist) >= 2:
        prev_close = float(hist.iloc[-2]["Close"])
        if prev_close > 0:
            change_pct = ((price - prev_close) / prev_close) * 100

    ts_raw = hist.index[-1]
    if ts_raw.tzinfo:
        ts_ist = ts_raw.tz_convert(IST)
    else:
        ts_ist = ts_raw.tz_localize("UTC").tz_convert(IST)

    return {
        "price": price,
        "change_pct": change_pct,
        "timestamp": ts_ist.strftime("%Y-%m-%d %H:%M:%S IST"),
        "source": "Yahoo Finance",
    }


def _fetch_usd_inr() -> float:
    """Fetch live USD/INR rate; falls back to 85.0 on failure."""
    try:
        ticker = yf.Ticker("INR=X")
        hist = ticker.history(period="5d")
        if not hist.empty:
            return float(hist.iloc[-1]["Close"])
    except Exception as exc:
        log.warning("Could not fetch USD/INR rate: %s. Using fallback.", exc)
    return 85.0


def _fetch_precious_metal_inr_per_gram(ticker_symbol: str) -> Optional[dict]:
    """
    Fetch a precious-metal price and convert to INR per gram.

    Metal futures (GC=F, SI=F) are quoted in USD per troy ounce.
    Conversion: price_inr_per_gram = (price_usd / 31.1035) * usd_inr_rate
    """
    metal_data = _fetch_stock(ticker_symbol)
    if metal_data is None:
        return None

    usd_inr = _fetch_usd_inr()
    price_usd_per_oz = metal_data["price"]
    price_inr_per_gram = (price_usd_per_oz / GRAMS_PER_TROY_OUNCE) * usd_inr

    return {
        "price": round(price_inr_per_gram, 2),
        "change_pct": metal_data["change_pct"],
        "timestamp": metal_data["timestamp"],
        "source": f"Yahoo Finance (1 oz = ${price_usd_per_oz:,.2f}, USD/INR = {usd_inr:.2f})",
    }


# ---------------------------------------------------------------------------
# Single-asset dispatcher
# ---------------------------------------------------------------------------


def fetch_asset(name: str) -> Optional[AssetPrice]:
    """Fetch a single asset by its registry name."""
    if name not in ASSET_REGISTRY:
        log.error("Unknown asset: %s", name)
        return None

    fetcher_type, identifier, currency = ASSET_REGISTRY[name]
    log.info("Fetching %s (%s) ...", name, identifier)

    if fetcher_type == "crypto":
        data = _retry(_fetch_crypto, identifier, currency.lower(), label=name)
    elif fetcher_type == "gold":
        data = _retry(_fetch_precious_metal_inr_per_gram, identifier, label=name)
    elif fetcher_type == "stock":
        data = _retry(_fetch_stock, identifier, label=name)
    else:
        log.error("Unknown fetcher type '%s' for %s", fetcher_type, name)
        return None

    if data is None:
        return None

    return AssetPrice(
        name=name,
        price=data["price"],
        currency=currency,
        change_pct=data.get("change_pct"),
        timestamp=data["timestamp"],
        source=data["source"],
    )


# ---------------------------------------------------------------------------
# Concurrent orchestrator
# ---------------------------------------------------------------------------


def fetch_all(
    asset_names: list[str],
    use_cache: bool = True,
) -> tuple[list[AssetPrice], list[str]]:
    """
    Fetch all requested assets concurrently.

    Returns (results, errors) where errors is a list of failure messages.
    """
    results: list[AssetPrice] = []
    errors: list[str] = []

    cache = load_cache() if use_cache else {}

    to_fetch: list[str] = []
    for name in asset_names:
        cached = get_cached(name, cache) if use_cache else None
        if cached:
            log.info("Using cached price for %s (< %ds old)", name, CACHE_TTL_SECONDS)
            results.append(cached)
        else:
            to_fetch.append(name)

    if not to_fetch:
        return results, errors

    with ThreadPoolExecutor(max_workers=min(len(to_fetch), 8)) as pool:
        future_to_name = {
            pool.submit(fetch_asset, name): name for name in to_fetch
        }
        for future in as_completed(future_to_name):
            name = future_to_name[future]
            try:
                result = future.result()
                if result:
                    results.append(result)
                else:
                    errors.append(f"Failed to fetch {name}")
            except Exception as exc:
                log.error("Unexpected error fetching %s: %s", name, exc)
                errors.append(f"Failed to fetch {name}: {exc}")

    # Preserve the order the user requested
    order = {name: i for i, name in enumerate(asset_names)}
    results.sort(key=lambda r: order.get(r.name, 999))

    if use_cache and results:
        save_cache(results)

    return results, errors
