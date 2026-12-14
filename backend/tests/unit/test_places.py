"""Locations map to Adzuna country codes without a model."""

import pytest

from scout.domain.places import resolve_location


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Bangalore", ("Bangalore", "in")),
        ("Bengaluru", ("Bengaluru", "in")),
        ("Bangalore, India", ("Bangalore", "in")),
        ("Mumbai", ("Mumbai", "in")),
        ("New Delhi", ("New Delhi", "in")),
        ("Pune, Maharashtra", ("Pune, Maharashtra", "in")),
        ("Hyderabad", ("Hyderabad", "in")),
        ("Chennai", ("Chennai", "in")),
        ("India", ("India", "in")),
        ("London, UK", ("London", "gb")),
        ("New York, US", ("New York", "us")),
        ("Sydney, Australia", ("Sydney", "au")),
        ("Dallas, Texas", ("Dallas, Texas", "us")),
        ("Texas", ("Texas", "us")),
        ("Toronto", ("Toronto", "ca")),
        ("Washington, DC", ("Washington, DC", "us")),
    ],
)
def test_known_places(text: str, expected: tuple[str, str]) -> None:
    assert resolve_location(text) == expected


@pytest.mark.parametrize("text", ["", "Tokyo", "Lagos, Nigeria", "Software Engineer"])
def test_unknown_places(text: str) -> None:
    assert resolve_location(text) is None
