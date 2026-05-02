"""Data models for market price results."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class AssetPrice:
    """Holds the fetched price data for a single asset."""

    name: str
    price: float
    currency: str
    change_pct: Optional[float]
    timestamp: str
    source: str
