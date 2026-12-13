"""The exchange rate port. Optional: without it, salaries stay in the local currency."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class FxQuote:
    base: str
    quote: str
    rate: float  # 1 base = rate quote
    date: str  # the day the rate was published, YYYY-MM-DD
    source: str


class FxError(Exception):
    """No usable rate. The message is safe to show."""


class FxRates(Protocol):
    async def rate(self, base: str, quote: str) -> FxQuote: ...
