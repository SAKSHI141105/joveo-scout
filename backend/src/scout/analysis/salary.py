"""Salary normalization: one annual figure per posting, then median and middle 50%.

Python owns every number here. The LLM may only tell us a pay period it read in the
text (``salary_period_by_posting``); the values themselves come from the provider.
"""

from __future__ import annotations

import re
import statistics
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from scout.domain.analysis import SalaryStats
from scout.domain.models import Posting, SalaryPeriod

ANNUAL_FACTOR: dict[str, int] = {"hour": 2080, "day": 260, "week": 52, "month": 12, "year": 1}

# Below the first number a value is read as hourly, below the second as monthly.
# Used only when neither the LLM nor the text states a period.
MAGNITUDE: dict[str, tuple[float, float]] = {
    "USD": (200, 10_000),
    "CAD": (200, 10_000),
    "AUD": (200, 10_000),
    "NZD": (200, 10_000),
    "SGD": (200, 15_000),
    "CHF": (200, 15_000),
    "GBP": (150, 8_000),
    "EUR": (150, 8_000),
    "PLN": (300, 30_000),
    "BRL": (300, 30_000),
    "MXN": (1_000, 100_000),
    "ZAR": (1_000, 100_000),
    "INR": (1_000, 100_000),
}
DEFAULT_MAGNITUDE = (200, 10_000)

LAKH = 100_000

# A period word counts only next to a number ("45/hr", "3,000 per month") or inside a pay
# phrase ("hourly rate", "per annum"), so "daily standups" or "a year of experience" do not.
_NUM = r"\d[\d,.]*\s*k?\s*"
_UNITS: dict[SalaryPeriod, str] = {
    "hour": r"(?:per|an|/)\s*(?:hour|hr)\b|p/?h\b",
    "day": r"(?:per|a|/)\s*day\b|p/?d\b",
    "week": r"(?:per|a|/)\s*(?:week|wk)\b|p/?w\b",
    "month": r"(?:per|a|/)\s*(?:month|mo)\b|pcm\b",
    "year": r"(?:per|a|/)\s*(?:year|yr|annum)\b|p\.?a\b\.?|lpa\b",
}
_PHRASES: dict[SalaryPeriod, str] = {
    "hour": r"\bhourly (?:rate|pay|wage)",
    "day": r"\b(?:daily|day) rate",
    "week": r"\bweekly (?:pay|wage|rate)",
    "month": r"\bmonthly (?:salary|pay|stipend)",
    "year": r"\b(?:annual salary|per annum|annual ctc|lpa)\b",
}
_PATTERNS: dict[SalaryPeriod, re.Pattern[str]] = {
    period: re.compile(rf"{_NUM}(?:{_UNITS[period]})|{_PHRASES[period]}") for period in _UNITS
}
_LAKH_WORDS = re.compile(r"\b(lpa|lakhs?|lacs?)\b")


@dataclass(frozen=True)
class SalaryPoint:
    """One posting's pay as an annual figure, with how the period was decided."""

    posting_id: str
    annual: float
    period: SalaryPeriod
    source: str  # "stated" (LLM read it), "text" (regex), "magnitude" (guess)


def raw_value(posting: Posting) -> float | None:
    """Midpoint of min and max, or the single value given. Zero or negative counts as missing."""
    lo = posting.salary_min if posting.salary_min and posting.salary_min > 0 else None
    hi = posting.salary_max if posting.salary_max and posting.salary_max > 0 else None
    if lo is None and hi is None:
        return None
    if lo is None:
        return hi
    if hi is None:
        return lo
    if lo > hi:
        lo, hi = hi, lo
    return (lo + hi) / 2


def period_from_text(text: str) -> SalaryPeriod | None:
    """The one pay period the text names, or None if it names none or several."""
    found = {period for period, pattern in _PATTERNS.items() if pattern.search(text.lower())}
    return found.pop() if len(found) == 1 else None


def period_from_magnitude(value: float, currency: str) -> SalaryPeriod:
    hourly_below, monthly_below = MAGNITUDE.get(currency.upper(), DEFAULT_MAGNITUDE)
    if value < hourly_below:
        return "hour"
    if value < monthly_below:
        return "month"
    return "year"


def to_point(
    posting: Posting, currency: str, stated: SalaryPeriod | str | None = None
) -> SalaryPoint | None:
    """Annualize one posting's disclosed pay. Predicted salaries never count."""
    if posting.salary_is_predicted:
        return None
    value = raw_value(posting)
    if value is None:
        return None
    text = f"{posting.title} {posting.snippet}"
    # "12 LPA" sometimes arrives as 12 rather than 1,200,000.
    if currency.upper() == "INR" and value < 100 and _LAKH_WORDS.search(text.lower()):
        return SalaryPoint(posting.id, value * LAKH, "year", "text")
    if stated in ANNUAL_FACTOR:
        period: SalaryPeriod = stated  # type: ignore[assignment]
        source = "stated"
    elif (from_text := period_from_text(text)) is not None:
        period, source = from_text, "text"
    else:
        period, source = period_from_magnitude(value, currency), "magnitude"
    return SalaryPoint(posting.id, value * ANNUAL_FACTOR[period], period, source)


def drop_outliers(points: list[SalaryPoint], factor: float) -> tuple[list[SalaryPoint], int]:
    """Drop values more than ``factor`` times away from the median, in either direction."""
    if len(points) < 3:
        return points, 0
    mid = statistics.median(p.annual for p in points)
    kept = [p for p in points if mid / factor <= p.annual <= mid * factor]
    return kept, len(points) - len(kept)


def salary_stats(
    postings: Iterable[Posting],
    currency: str,
    stated_periods: Mapping[str, str] | None = None,
    *,
    min_disclosed: int = 5,
    outlier_factor: float = 5.0,
) -> SalaryStats:
    """Salary figures over the relevant postings passed in. Numbers are annual."""
    stated_periods = stated_periods or {}
    relevant = list(postings)
    predicted = sum(1 for p in relevant if p.salary_is_predicted and raw_value(p) is not None)
    points = [
        point
        for p in relevant
        if (point := to_point(p, currency, stated_periods.get(p.id))) is not None
    ]
    kept, outliers = drop_outliers(points, outlier_factor)
    conversions = Counter(p.period for p in kept if p.period != "year")

    stats = SalaryStats(
        currency=currency,
        n_relevant=len(relevant),
        n_disclosed=len(points),
        n_predicted_excluded=predicted,
        n_missing=len(relevant) - len(points) - predicted,
        n_outliers_excluded=outliers,
        n_period_guessed=sum(1 for p in kept if p.source == "magnitude" and p.period != "year"),
        disclosure_share=len(points) / len(relevant) if relevant else 0.0,
        conversions=dict(sorted(conversions.items())),
        evidence_ids=[p.posting_id for p in kept],
    )
    if kept:
        values = sorted(p.annual for p in kept)
        stats.minimum, stats.maximum = values[0], values[-1]
    if len(kept) >= min_disclosed:
        p25, p50, p75 = statistics.quantiles([p.annual for p in kept], n=4, method="inclusive")
        stats.p25, stats.median, stats.p75 = p25, p50, p75
        stats.band_available = True
    else:
        stats.note = (
            f"Only {len(kept)} postings disclosed a salary, fewer than {min_disclosed}, "
            "so no salary band is given."
        )
    return stats


def pay_dispersion(stats: SalaryStats) -> float | None:
    """(P75 - P25) / median, only when a band exists."""
    if not stats.band_available or not stats.median:
        return None
    assert stats.p25 is not None and stats.p75 is not None
    return (stats.p75 - stats.p25) / stats.median


def convert_salary(
    stats: SalaryStats, rate: float, currency: str, date: str, source: str
) -> SalaryStats:
    """Multiply every money figure by one rate. Counts and shares do not change."""

    def times(value: float | None) -> float | None:
        return None if value is None else value * rate

    return stats.model_copy(
        update={
            "currency": currency,
            "median": times(stats.median),
            "p25": times(stats.p25),
            "p75": times(stats.p75),
            "minimum": times(stats.minimum),
            "maximum": times(stats.maximum),
            "converted_from": stats.currency,
            "fx_rate": rate,
            "fx_date": date,
            "fx_source": source,
        }
    )
