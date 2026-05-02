"""
Constants, user configuration persistence, and file-based price cache.
"""

from __future__ import annotations

import json
import logging
import time
from dataclasses import asdict
from pathlib import Path
from typing import Optional
from zoneinfo import ZoneInfo

from models import AssetPrice
from assets import ASSET_REGISTRY, FALLBACK_ASSETS

log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Timezone
# ---------------------------------------------------------------------------

IST = ZoneInfo("Asia/Kolkata")

# ---------------------------------------------------------------------------
# Network / retry
# ---------------------------------------------------------------------------

COINGECKO_BASE = "https://api.coingecko.com/api/v3"
REQUEST_TIMEOUT = 15          # seconds per HTTP request
MAX_RETRIES = 2
RETRY_DELAY = 2               # seconds between retries

# ---------------------------------------------------------------------------
# Precious-metal conversion
# ---------------------------------------------------------------------------

GRAMS_PER_TROY_OUNCE = 31.1035

# ---------------------------------------------------------------------------
# Cache
# ---------------------------------------------------------------------------

CACHE_TTL_SECONDS = 60
CACHE_FILE = Path(__file__).parent / ".price_cache.json"

# ---------------------------------------------------------------------------
# User config
# ---------------------------------------------------------------------------

USER_CONFIG_FILE = Path(__file__).parent / ".market_fetch_config.json"

# ---------------------------------------------------------------------------
# ANSI colours (no external dependency)
# ---------------------------------------------------------------------------

GREEN  = "\033[92m"
RED    = "\033[91m"
DIM    = "\033[2m"
BOLD   = "\033[1m"
CYAN   = "\033[96m"
YELLOW = "\033[93m"
RESET  = "\033[0m"


# ---------------------------------------------------------------------------
# User config helpers
# ---------------------------------------------------------------------------


def load_user_config() -> dict:
    """Load the persisted user config, or return an empty dict."""
    if not USER_CONFIG_FILE.exists():
        return {}
    try:
        return json.loads(USER_CONFIG_FILE.read_text())
    except (json.JSONDecodeError, OSError):
        return {}


def save_user_config(config: dict) -> None:
    """Write user config to disk."""
    try:
        USER_CONFIG_FILE.write_text(json.dumps(config, indent=2))
    except OSError as exc:
        log.error("Could not save config: %s", exc)


def get_default_assets() -> list[str]:
    """Return the user's saved default assets, falling back to FALLBACK_ASSETS."""
    config = load_user_config()
    assets = config.get("default_assets")
    if assets and isinstance(assets, list):
        valid = [a for a in assets if a in ASSET_REGISTRY]
        if valid:
            return valid
    return list(FALLBACK_ASSETS)


# ---------------------------------------------------------------------------
# Price cache helpers
# ---------------------------------------------------------------------------


def load_cache() -> dict:
    """Load the file cache; returns empty dict if expired or missing."""
    if not CACHE_FILE.exists():
        return {}
    try:
        data = json.loads(CACHE_FILE.read_text())
        if time.time() - data.get("_ts", 0) > CACHE_TTL_SECONDS:
            return {}
        return data
    except (json.JSONDecodeError, OSError):
        return {}


def save_cache(results: list[AssetPrice]) -> None:
    """Persist fetched results to the file cache."""
    payload: dict = {"_ts": time.time()}
    for r in results:
        payload[r.name] = asdict(r)
    try:
        CACHE_FILE.write_text(json.dumps(payload, indent=2))
    except OSError:
        pass


def get_cached(name: str, cache: dict) -> Optional[AssetPrice]:
    """Return a cached AssetPrice if present, else None."""
    if name in cache and isinstance(cache[name], dict):
        return AssetPrice(**cache[name])
    return None
