"""Job-seeker checks: rule-based counts over ad text, each with posting ids."""

from __future__ import annotations

import pytest

from scout.analysis.seeker import is_entry_level, min_years, red_flags, seeker_stats
from scout.domain.models import Posting


def ad(pid: str, title: str = "Data Analyst", text: str = "") -> Posting:
    return Posting(id=pid, title=title, snippet=text)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Needs 3+ years of experience", 3),
        ("2-4 yrs in SQL", 2),
        ("1 to 3 years in analytics", 1),
        ("minimum 5 years", 5),
        ("Freshers welcome", None),
        ("Founded 120 years ago", None),
        ("Version 2.5 years", None),
        ("0-1 year experience", 0),
    ],
)
def test_min_years(text: str, expected: int | None) -> None:
    assert min_years(text) == expected


def test_entry_level_by_title_or_seniority() -> None:
    assert is_entry_level(ad("a", "Junior Data Analyst"), None)
    assert is_entry_level(ad("b", "Graduate Trainee"), None)
    assert is_entry_level(ad("c", "Data Analyst"), "junior")
    assert not is_entry_level(ad("d", "Senior Data Analyst"), "senior")
    assert not is_entry_level(ad("e", "International Sales Lead"), None)


def test_red_flags() -> None:
    assert red_flags("Pay a registration fee and apply on WhatsApp") == [
        "Asks for a fee or deposit",
        "Contact only by WhatsApp or Telegram",
    ]
    assert red_flags("Earn 5000 per day, no interview") == ["Promises fast easy money"]
    assert red_flags("Python, SQL, Tableau") == []


def test_seeker_stats_counts_and_ids() -> None:
    postings = [
        ad("1", "Junior Data Analyst", "Needs 3 years of experience"),
        ad("2", "Junior Data Analyst", "Freshers welcome"),
        ad("3", "Data Analyst", "5+ years"),
        ad("4", "Data Analyst", "Telegram only. Security deposit needed."),
    ]
    stats = seeker_stats(postings, {"2": "junior"}, stale_ids=["3"])
    assert stats.n_postings == 4
    assert stats.n_years_stated == 2
    assert {i.name: i.evidence_ids for i in stats.experience} == {
        "2 to 4 years": ["1"],
        "5 or more years": ["3"],
    }
    assert stats.entry_ids == ["1", "2"]
    assert stats.entry_mismatch_ids == ["1"]
    assert stats.fresher_ids == ["2"]
    assert stats.fresher_share == 0.25
    assert stats.stale_ids == ["3"]
    assert stats.red_flag_ids == ["4"]
    assert [i.name for i in stats.red_flags] == [
        "Asks for a fee or deposit",
        "Contact only by WhatsApp or Telegram",
    ]


def test_seeker_stats_empty() -> None:
    stats = seeker_stats([], {}, [])
    assert stats.n_postings == 0
    assert stats.red_flags == []
