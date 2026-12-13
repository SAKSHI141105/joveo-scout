"""Confidence tags. Every insight gets one from its own sample size and a consistency check."""

from __future__ import annotations

from dataclasses import dataclass

from scout.config import Settings
from scout.domain.brief import Confidence


@dataclass(frozen=True)
class Thresholds:
    """Every tunable cut-off in one place, read from settings."""

    high_n: int = 30
    medium_n: int = 10
    salary_dispersion_max: float = 0.6
    skill_share_min: float = 0.25
    demand_min_employers: int = 5
    fresh_days: int = 30
    hard_fresh_min: int = 20
    hard_stale_min: float = 0.4
    hard_dispersion_min: float = 0.6
    competitive_breadth_min: int = 15
    competitive_top3_max: float = 0.5
    competitive_fresh_min: int = 50

    @classmethod
    def from_settings(cls, settings: Settings) -> Thresholds:
        return cls(
            high_n=settings.confidence_high_n,
            medium_n=settings.confidence_medium_n,
            salary_dispersion_max=settings.salary_dispersion_max,
            skill_share_min=settings.skill_share_min,
            demand_min_employers=settings.demand_min_employers,
            fresh_days=settings.fresh_days,
            hard_fresh_min=settings.outlook_hard_fresh_min,
            hard_stale_min=settings.outlook_hard_stale_min,
            hard_dispersion_min=settings.outlook_hard_dispersion_min,
            competitive_breadth_min=settings.outlook_competitive_breadth_min,
            competitive_top3_max=settings.outlook_competitive_top3_max,
            competitive_fresh_min=settings.outlook_competitive_fresh_min,
        )


DEFAULT = Thresholds()


def confidence_for(n: int, consistent: bool, t: Thresholds = DEFAULT) -> Confidence:
    """High needs enough postings and a consistent signal. Under ``medium_n`` is always Low."""
    if n < t.medium_n:
        return "Low"
    if n >= t.high_n and consistent:
        return "High"
    return "Medium"


def salary_consistent(dispersion: float | None, t: Thresholds = DEFAULT) -> bool:
    """A band is consistent when the middle 50% is not wider than ``salary_dispersion_max``."""
    return dispersion is not None and dispersion <= t.salary_dispersion_max


def skill_consistent(share: float, t: Thresholds = DEFAULT) -> bool:
    return share >= t.skill_share_min


def demand_consistent(distinct_employers: int, t: Thresholds = DEFAULT) -> bool:
    """One employer posting forty ads is not a market."""
    return distinct_employers >= t.demand_min_employers
