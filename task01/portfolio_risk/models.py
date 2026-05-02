"""
Data models for the portfolio risk calculator.

Pure data definitions — no business logic, no I/O.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Asset:
    """A single asset in the portfolio."""

    name: str
    allocation_pct: float
    expected_crash_pct: float

    @property
    def risk_score(self) -> float:
        """Risk contribution = allocation weight * absolute crash magnitude.

        This is a property of the asset itself, independent of scenario severity.
        The assignment defines largest_risk_asset as the asset with the highest
        ``allocation * crash magnitude``.
        """
        return self.allocation_pct * abs(self.expected_crash_pct)

    def post_crash_value(self, total_value: float, severity: float = 1.0) -> float:
        """Value of this asset after a crash of the given severity.

        Args:
            total_value: Total portfolio value in INR.
            severity:    Crash multiplier (1.0 = worst, 0.5 = moderate).
        """
        pre_crash = total_value * (self.allocation_pct / 100.0)
        crash_applied = self.expected_crash_pct * severity
        return pre_crash * (1.0 + crash_applied / 100.0)


@dataclass
class Portfolio:
    """A portfolio with total value, monthly expenses, and a list of assets."""

    total_value_inr: float
    monthly_expenses_inr: float
    assets: list[Asset] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict) -> Portfolio:
        """Create a Portfolio from the raw dictionary format specified in the assignment.

        Raises ValueError with a helpful message if required keys are missing
        or asset dicts have unexpected fields.
        """
        required_keys = ("total_value_inr", "monthly_expenses_inr", "assets")
        missing = [k for k in required_keys if k not in data]
        if missing:
            raise ValueError(f"Portfolio dict missing required keys: {missing}")

        assets: list[Asset] = []
        for i, raw_asset in enumerate(data["assets"]):
            try:
                assets.append(Asset(**raw_asset))
            except TypeError as e:
                raise ValueError(f"Asset at index {i} has invalid fields: {e}") from e

        return cls(
            total_value_inr=data["total_value_inr"],
            monthly_expenses_inr=data["monthly_expenses_inr"],
            assets=assets,
        )
