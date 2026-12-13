"""Checking the user's edits to the search plan."""

import pytest

from scout.domain.models import SearchPlan
from scout.graph.nodes.plan import apply_edit, read_decision

PLAN = SearchPlan(title_variants=["Data Analyst"], location="Bangalore", country_code="in")


def test_titles_are_tidied_and_deduplicated() -> None:
    edited = apply_edit(
        PLAN, {"title_variants": ["  data   analyst", "BI Analyst", "Data Analyst"]}
    )
    assert edited.title_variants == ["data analyst", "BI Analyst"]
    assert edited.country_code == "in"


def test_location_and_dates_change() -> None:
    edited = apply_edit(PLAN, {"location": " Pune ", "max_days_old": 30, "target_postings": 80})
    assert (edited.location, edited.max_days_old, edited.target_postings) == ("Pune", 30, 80)


def test_same_country_is_allowed() -> None:
    assert apply_edit(PLAN, {"country_code": "IN"}).country_code == "in"


@pytest.mark.parametrize(
    ("edit", "reason"),
    [
        ("titles please", "did not come through"),
        ({"title_variants": []}, "at least one"),
        ({"title_variants": ["  ", ""]}, "at least one"),
        ({"title_variants": "Data Analyst"}, "list"),
        ({"title_variants": ["x" * 81]}, "too long"),
        ({"title_variants": [f"Title {i}" for i in range(6)]}, "at most 5"),
        ({"country_code": "us"}, "country cannot"),
        ({"radius_km": 5}, "cannot be changed"),
        ({"max_days_old": 365}, "1 to 120 days"),
        ({"max_days_old": "soon"}, "1 to 120 days"),
        ({"target_postings": 5}, "10 to 600"),
        ({"location": 42}, "place name"),
    ],
)
def test_bad_edits_explain_why(edit: object, reason: str) -> None:
    with pytest.raises(ValueError, match=reason):
        apply_edit(PLAN, edit)


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        ("Approve", ("approve", None)),
        ({"decision": "edit", "plan": {"location": "Pune"}}, ("edit", {"location": "Pune"})),
        ({"decision": " CANCEL "}, ("cancel", None)),
        (None, ("", None)),
        (["approve"], ("", None)),
    ],
)
def test_read_decision(answer: object, expected: tuple[str, object]) -> None:
    assert read_decision(answer) == expected
