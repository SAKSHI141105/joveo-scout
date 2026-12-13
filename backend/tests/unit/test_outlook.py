"""Outlook rules: each boundary, and exactly one label every time."""

from __future__ import annotations

import itertools

import pytest

from scout.analysis.outlook import OutlookSignals, decide_outlook


def signals(
    fresh: int = 0,
    breadth: int = 0,
    top3: float = 1.0,
    stale: float = 0.0,
    dispersion: float | None = None,
) -> OutlookSignals:
    return OutlookSignals(
        fresh_volume=fresh,
        employer_breadth=breadth,
        top3_share=top3,
        stale_share=stale,
        pay_dispersion=dispersion,
    )


def test_hard_to_fill_on_stale_ads() -> None:
    d = decide_outlook(signals(fresh=20, stale=0.4))
    assert d.label == "Hard to fill"
    assert "open" in d.rule


def test_hard_to_fill_on_stretched_pay() -> None:
    d = decide_outlook(signals(fresh=20, dispersion=0.6))
    assert d.label == "Hard to fill"
    assert "pay" in d.rule


def test_hard_to_fill_needs_fresh_volume() -> None:
    assert decide_outlook(signals(fresh=19, stale=0.9)).label == "Favourable"


def test_hard_to_fill_boundaries_just_below() -> None:
    assert decide_outlook(signals(fresh=20, stale=0.39, dispersion=0.59)).label == "Favourable"


def test_competitive_on_breadth() -> None:
    assert decide_outlook(signals(breadth=15, top3=0.49)).label == "Competitive"
    assert decide_outlook(signals(breadth=14, top3=0.2)).label == "Favourable"
    assert decide_outlook(signals(breadth=20, top3=0.5)).label == "Favourable"


def test_competitive_on_volume() -> None:
    assert decide_outlook(signals(fresh=50, breadth=5, stale=0.1)).label == "Competitive"
    assert decide_outlook(signals(fresh=49, breadth=5, stale=0.1)).label == "Favourable"


def test_one_employer_flooding_ads_is_not_competitive() -> None:
    assert decide_outlook(signals(fresh=80, breadth=1, top3=1.0)).label == "Favourable"


def test_hard_to_fill_wins_over_competitive() -> None:
    d = decide_outlook(signals(fresh=60, breadth=30, top3=0.1, stale=0.5))
    assert d.label == "Hard to fill"


def test_no_data_is_favourable() -> None:
    assert decide_outlook(signals()).label == "Favourable"


@pytest.mark.parametrize(
    ("fresh", "breadth", "top3", "stale", "dispersion"),
    list(itertools.product([0, 20, 50], [0, 5, 15], [0.2, 0.8], [0.0, 0.5], [None, 0.3, 0.9])),
)
def test_always_exactly_one_label(
    fresh: int, breadth: int, top3: float, stale: float, dispersion: float | None
) -> None:
    d = decide_outlook(signals(fresh, breadth, top3, stale, dispersion))
    assert d.label in {"Favourable", "Competitive", "Hard to fill"}
    assert d.rule
