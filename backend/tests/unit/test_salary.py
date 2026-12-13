"""Salary normalization: hand-computed fixtures, no network."""

from __future__ import annotations

import pytest

from scout.analysis.salary import (
    pay_dispersion,
    period_from_magnitude,
    period_from_text,
    raw_value,
    salary_stats,
    to_point,
)
from scout.domain.models import Posting


def post(
    pid: str,
    lo: float | None = None,
    hi: float | None = None,
    *,
    predicted: bool = False,
    snippet: str = "",
) -> Posting:
    return Posting(
        id=f"adzuna:{pid}",
        title="Data Analyst",
        salary_min=lo,
        salary_max=hi,
        salary_is_predicted=predicted,
        snippet=snippet,
    )


def annual(*values: float) -> list[Posting]:
    return [post(str(i), v, v) for i, v in enumerate(values)]


def test_quartiles_odd_count() -> None:
    stats = salary_stats(annual(50_000, 10_000 * 3, 40_000, 20_000 * 1.5, 45_000), "USD")
    # Sorted: 30k, 30k, 40k, 45k, 50k. Inclusive quartiles sit on positions 1, 2, 3.
    assert stats.band_available
    assert (stats.p25, stats.median, stats.p75) == (30_000, 40_000, 45_000)
    assert (stats.minimum, stats.maximum) == (30_000, 50_000)


def test_quartiles_even_count_interpolate() -> None:
    stats = salary_stats(annual(10_000, 20_000, 30_000, 40_000, 50_000, 60_000), "USD")
    # Positions 1.25, 2.5, 3.75 between sorted values.
    assert stats.p25 == pytest.approx(22_500)
    assert stats.median == pytest.approx(35_000)
    assert stats.p75 == pytest.approx(47_500)
    assert pay_dispersion(stats) == pytest.approx(25_000 / 35_000)


def test_midpoint_of_range() -> None:
    assert raw_value(post("a", 40_000, 60_000)) == 50_000


def test_min_only_and_max_only() -> None:
    assert raw_value(post("a", 40_000, None)) == 40_000
    assert raw_value(post("a", None, 70_000)) == 70_000


def test_min_greater_than_max_is_swapped() -> None:
    assert raw_value(post("a", 90_000, 60_000)) == 75_000


def test_zero_and_negative_count_as_missing() -> None:
    assert raw_value(post("a", 0, 0)) is None
    assert raw_value(post("a", 0, 50_000)) == 50_000
    assert raw_value(post("a", -5, None)) is None


def test_no_salaries() -> None:
    stats = salary_stats([post(str(i)) for i in range(8)], "INR")
    assert stats.n_relevant == 8
    assert stats.n_disclosed == 0
    assert stats.n_missing == 8
    assert stats.disclosure_share == 0.0
    assert not stats.band_available
    assert stats.median is None
    assert stats.note and "no salary band" in stats.note


def test_under_five_disclosed_gives_no_band() -> None:
    stats = salary_stats([*annual(40_000, 50_000, 60_000, 70_000), post("x")], "USD")
    assert stats.n_disclosed == 4
    assert not stats.band_available
    assert stats.median is None and stats.p25 is None
    assert (stats.minimum, stats.maximum) == (40_000, 70_000)
    assert stats.disclosure_share == pytest.approx(4 / 5)


def test_predicted_excluded() -> None:
    postings = [
        *annual(40_000, 50_000, 60_000, 70_000, 80_000),
        post("p1", 999_000, 999_000, predicted=True),
        post("p2", 1_000, 1_000, predicted=True),
        post("none"),
    ]
    stats = salary_stats(postings, "USD")
    assert stats.n_relevant == 8
    assert stats.n_disclosed == 5
    assert stats.n_predicted_excluded == 2
    assert stats.n_missing == 1
    assert stats.disclosure_share == pytest.approx(5 / 8)
    assert stats.median == 60_000
    assert "adzuna:p1" not in stats.evidence_ids


def test_mixed_periods() -> None:
    postings = [
        post("h", 30, 30, snippet="Pay is $30 per hour."),  # 62,400
        post("m", 5_000, 5_000, snippet="Paid 5,000/month"),  # 60,000
        post("y1", 58_000, 58_000),
        post("y2", 61_000, 61_000),
        post("y3", 64_000, 64_000),
    ]
    stats = salary_stats(postings, "USD")
    assert stats.conversions == {"hour": 1, "month": 1}
    assert stats.n_period_guessed == 0
    assert stats.median == 61_000
    assert stats.minimum == 58_000
    assert stats.maximum == 64_000


def test_period_stated_by_llm_wins_over_magnitude() -> None:
    point = to_point(post("a", 400, 400), "USD", stated="day")
    assert point is not None
    assert (point.period, point.source, point.annual) == ("day", "stated", 104_000)


def test_magnitude_guess_is_counted() -> None:
    postings = annual(25, 60_000, 62_000, 64_000, 66_000)
    stats = salary_stats(postings, "USD")
    assert stats.conversions == {"hour": 1}
    assert stats.n_period_guessed == 1


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("$45/hr, contract", "hour"),
        ("Rs 40,000 per month", "month"),
        ("£35k p.a. plus bonus", "year"),
        ("12 LPA fixed", "year"),
        ("£450 a day, inside IR35", "day"),
        ("Join our daily standups", None),
        ("5 years of experience, monthly reports", None),
        ("$30 per hour or $5,000 per month", None),
    ],
)
def test_period_from_text(text: str, expected: str | None) -> None:
    assert period_from_text(text) == expected


@pytest.mark.parametrize(
    ("value", "currency", "expected"),
    [
        (45, "USD", "hour"),
        (6_000, "USD", "month"),
        (85_000, "USD", "year"),
        (40_000, "INR", "month"),
        (900_000, "INR", "year"),
        (6_000, "XYZ", "month"),
    ],
)
def test_period_from_magnitude(value: float, currency: str, expected: str) -> None:
    assert period_from_magnitude(value, currency) == expected


def test_lakhs_written_as_small_number() -> None:
    point = to_point(post("a", 10, 14, snippet="Salary 10 to 14 LPA"), "INR")
    assert point is not None
    assert point.annual == 1_200_000


def test_absurd_outliers_dropped_and_counted() -> None:
    postings = annual(1, 900_000, 950_000, 1_000_000, 1_050_000, 1_100_000, 99_000_000_000)
    stats = salary_stats(postings, "INR")
    # The 1 rupee posting reads as hourly (2,080 a year), still far below the rest.
    assert stats.n_outliers_excluded == 2
    assert stats.n_disclosed == 7
    assert stats.median == 1_000_000
    assert stats.maximum == 1_100_000


def test_outliers_need_enough_points() -> None:
    stats = salary_stats(annual(10_000, 900_000), "USD")
    assert stats.n_outliers_excluded == 0
