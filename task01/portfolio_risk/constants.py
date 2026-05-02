"""
Business-rule constants and shared type aliases.

Centralised here so thresholds are easy to find and change —
grep for this file to see every hard-coded rule.
"""

from typing import Literal

# A single asset holding more than this percentage triggers a concentration warning.
CONCENTRATION_THRESHOLD_PCT: float = 40

# Portfolio must survive at least this many months post-crash to pass the ruin test.
RUIN_THRESHOLD_MONTHS: int = 12

# Valid crash-scenario labels accepted by compute_risk_metrics().
Scenario = Literal["worst", "moderate", "both"]
