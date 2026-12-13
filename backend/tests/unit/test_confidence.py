"""Confidence boundaries and consistency checks."""

from __future__ import annotations

import pytest

from scout.analysis.confidence import (
    Thresholds,
    confidence_for,
    demand_consistent,
    salary_consistent,
    skill_consistent,
)
from scout.config import Settings


@pytest.mark.parametrize(
    ("n", "consistent", "expected"),
    [
        (0, True, "Low"),
        (9, True, "Low"),
        (10, True, "Medium"),
        (10, False, "Medium"),
        (29, True, "Medium"),
        (30, True, "High"),
        (30, False, "Medium"),
        (500, False, "Medium"),
    ],
)
def test_confidence_boundaries(n: int, consistent: bool, expected: str) -> None:
    assert confidence_for(n, consistent) == expected


def test_salary_consistency_boundary() -> None:
    assert salary_consistent(0.6)
    assert not salary_consistent(0.61)
    assert not salary_consistent(None)


def test_skill_consistency_boundary() -> None:
    assert skill_consistent(0.25)
    assert not skill_consistent(0.24)


def test_one_employer_is_not_a_market() -> None:
    assert not demand_consistent(1)
    assert not demand_consistent(4)
    assert demand_consistent(5)
    assert confidence_for(40, demand_consistent(1)) == "Medium"


def test_thresholds_come_from_settings() -> None:
    settings = Settings(_env_file=None, confidence_high_n=50, confidence_medium_n=20)  # type: ignore[call-arg]
    t = Thresholds.from_settings(settings)
    assert confidence_for(30, True, t) == "Medium"
    assert confidence_for(19, True, t) == "Low"
    assert confidence_for(50, True, t) == "High"
