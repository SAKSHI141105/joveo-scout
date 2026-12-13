"""Hiring outlook: one label, picked by code from demand-side signals.

Adzuna shows how many employers want this profile, not how many people have it, so the
label is a demand-side estimate. The LLM only writes the one-line reason.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

from scout.analysis.confidence import DEFAULT, Thresholds
from scout.domain.brief import OutlookLabel


@dataclass(frozen=True)
class OutlookSignals:
    fresh_volume: int
    employer_breadth: int
    top3_share: float
    stale_share: float
    pay_dispersion: float | None

    def as_dict(self) -> dict[str, float | int | None]:
        return asdict(self)


@dataclass(frozen=True)
class OutlookDecision:
    label: OutlookLabel
    rule: str  # which rule fired, in plain words, handed to the LLM for the reason


def decide_outlook(s: OutlookSignals, t: Thresholds = DEFAULT) -> OutlookDecision:
    """First matching rule wins, so exactly one label comes back."""
    stretched_pay = s.pay_dispersion is not None and s.pay_dispersion >= t.hard_dispersion_min
    if s.fresh_volume >= t.hard_fresh_min and (s.stale_share >= t.hard_stale_min or stretched_pay):
        why = (
            "ads stay open past a month"
            if s.stale_share >= t.hard_stale_min
            else "pay varies widely"
        )
        return OutlookDecision("Hard to fill", f"strong recent demand and {why}")
    if s.employer_breadth >= t.competitive_breadth_min and s.top3_share < t.competitive_top3_max:
        return OutlookDecision(
            "Competitive", "many different employers are hiring for this profile"
        )
    # A flood of fresh ads counts only if it comes from a real spread of employers.
    if s.fresh_volume >= t.competitive_fresh_min and s.employer_breadth >= t.demand_min_employers:
        return OutlookDecision("Competitive", "a high volume of recent postings")
    return OutlookDecision("Favourable", "moderate demand from a limited set of employers")
