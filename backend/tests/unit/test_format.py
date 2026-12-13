"""Number formatting for the brief."""

from __future__ import annotations

import pytest

from scout.render import format as fmt


@pytest.mark.parametrize(
    ("value", "currency", "expected"),
    [
        (750_000, "INR", "₹7.5 lakh"),
        (1_200_000, "INR", "₹12 lakh"),
        (12_345_678, "INR", "₹1.23 crore"),
        (45_000, "INR", "₹45,000"),
        (85_300, "USD", "$85,500"),
        (45.4, "USD", "$45"),
        (52_400, "EUR", "€52,500"),
        (41_000, "GBP", "£41,000"),
        (60_000, "XYZ", "60,000 XYZ"),
    ],
)
def test_money(value: float, currency: str, expected: str) -> None:
    assert fmt.money(value, currency) == expected


@pytest.mark.parametrize(
    ("share", "expected"), [(0.42, "42%"), (0.004, "under 1%"), (0.0, "0%"), (1.0, "100%")]
)
def test_percent(share: float, expected: str) -> None:
    assert fmt.percent(share) == expected


def test_count_and_days() -> None:
    assert fmt.count(1834) == "1,834"
    assert fmt.days(1.2) == "1 day"
    assert fmt.days(12.6) == "13 days"
