"""
Asset catalog, type groupings, and country presets.

Every tradeable asset lives here. To add a new asset, drop it into the
appropriate category in ASSET_TYPES -- the flat registry and type lookup
are built automatically.
"""

from __future__ import annotations

# ---------------------------------------------------------------------------
# Catalog -- grouped by asset class
# ---------------------------------------------------------------------------

ASSET_TYPES: dict[str, dict[str, tuple[str, str, str]]] = {
    "Crypto": {
        "BTC":   ("crypto", "bitcoin",     "USD"),
        "ETH":   ("crypto", "ethereum",    "USD"),
        "SOL":   ("crypto", "solana",      "USD"),
        "XRP":   ("crypto", "ripple",      "USD"),
        "BNB":   ("crypto", "binancecoin", "USD"),
        "ADA":   ("crypto", "cardano",     "USD"),
        "DOGE":  ("crypto", "dogecoin",    "USD"),
        "AVAX":  ("crypto", "avalanche-2", "USD"),
    },
    "Indian Indices": {
        "NIFTY50":   ("stock", "^NSEI",    "INR"),
        "SENSEX":    ("stock", "^BSESN",   "INR"),
        "BANKNIFTY": ("stock", "^NSEBANK", "INR"),
    },
    "US Indices": {
        "SP500":  ("stock", "^GSPC", "USD"),
        "NASDAQ": ("stock", "^IXIC", "USD"),
        "DOW":    ("stock", "^DJI",  "USD"),
    },
    "Commodities": {
        "GOLD":   ("gold", "GC=F", "INR/g"),
        "SILVER": ("gold", "SI=F", "INR/g"),
        "CRUDE":  ("stock", "CL=F", "USD"),
    },
    "Indian Stocks": {
        "RELIANCE": ("stock", "RELIANCE.NS", "INR"),
        "TCS":      ("stock", "TCS.NS",      "INR"),
        "INFY":     ("stock", "INFY.NS",     "INR"),
        "HDFCBANK": ("stock", "HDFCBANK.NS", "INR"),
        "ITC":      ("stock", "ITC.NS",      "INR"),
    },
    "US Stocks": {
        "AAPL":  ("stock", "AAPL",  "USD"),
        "MSFT":  ("stock", "MSFT",  "USD"),
        "GOOGL": ("stock", "GOOGL", "USD"),
        "AMZN":  ("stock", "AMZN",  "USD"),
        "TSLA":  ("stock", "TSLA",  "USD"),
        "NVDA":  ("stock", "NVDA",  "USD"),
    },
    "Forex": {
        "USDINR": ("stock", "INR=X",    "INR"),
        "EURUSD": ("stock", "EURUSD=X", "USD"),
        "GBPUSD": ("stock", "GBPUSD=X", "USD"),
    },
}

# ---------------------------------------------------------------------------
# Flat lookups (built from ASSET_TYPES)
# ---------------------------------------------------------------------------

# display_name -> (fetcher_type, identifier, currency)
ASSET_REGISTRY: dict[str, tuple[str, str, str]] = {}

# display_name -> type label (e.g. "Crypto", "Indian Indices")
ASSET_TO_TYPE: dict[str, str] = {}

for _type_name, _assets in ASSET_TYPES.items():
    for _name, _cfg in _assets.items():
        ASSET_REGISTRY[_name] = _cfg
        ASSET_TO_TYPE[_name] = _type_name

# ---------------------------------------------------------------------------
# Country presets
# ---------------------------------------------------------------------------

COUNTRY_PRESETS: dict[str, tuple[str, list[str]]] = {
    "IN": ("India",  ["NIFTY50", "SENSEX", "BANKNIFTY", "GOLD", "BTC", "RELIANCE", "USDINR"]),
    "US": ("US",     ["SP500", "NASDAQ", "DOW", "GOLD", "BTC", "AAPL", "TSLA"]),
    "GB": ("UK",     ["SP500", "GOLD", "BTC", "ETH", "GBPUSD"]),
    "GL": ("Global", ["BTC", "ETH", "SP500", "NIFTY50", "GOLD", "CRUDE", "EURUSD"]),
}

FALLBACK_ASSETS = ["BTC", "NIFTY50", "GOLD"]
