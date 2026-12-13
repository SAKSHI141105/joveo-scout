"""Demand, recency and mix figures with evidence ids."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from scout.analysis.stats import age_days, count_values, demand_stats, recency_stats
from scout.domain.models import Posting

NOW = datetime(2026, 12, 13, 12, 0, tzinfo=UTC)


def post(pid: str, company: str | None = "Acme", days: float | None = 1) -> Posting:
    created = None if days is None else NOW - timedelta(days=days)
    return Posting(id=pid, title="Data Analyst", company=company, created_at=created)


def test_age_handles_naive_dates_and_future() -> None:
    naive = Posting(id="a", title="x", created_at=datetime(2026, 12, 3, 12, 0))
    assert age_days(naive, NOW) == pytest.approx(10)
    future = post("f", days=-2)
    assert age_days(future, NOW) == 0.0
    assert age_days(post("n", days=None), NOW) is None


def test_recency_shares_and_evidence() -> None:
    postings = [post("a", days=2), post("b", days=10), post("c", days=30), post("d", days=45)]
    r = recency_stats(postings, NOW)
    assert r.n_dated == 4
    assert r.share_7d == 0.25
    assert r.share_30d == 0.75  # 30 days exactly still counts as fresh
    assert r.stale_share == 0.25
    assert r.median_age_days == pytest.approx(20)
    assert r.fresh_ids == ["a", "b", "c"]
    assert r.stale_ids == ["d"]


def test_no_dates() -> None:
    r = recency_stats([post("a", days=None), post("b", days=None)], NOW)
    assert r.n_dated == 0
    assert r.median_age_days is None
    assert r.stale_share == 0.0


def test_undated_postings_are_left_out_of_shares() -> None:
    r = recency_stats([post("a", days=40), post("b", days=None)], NOW)
    assert r.n_dated == 1
    assert r.stale_share == 1.0


def test_demand_counts_and_top_employers() -> None:
    postings = [
        post("1", "Acme"),
        post("2", "ACME"),
        post("3", "acme "),
        post("4", "Globex"),
        post("5", "Globex"),
        post("6", "Initech"),
        post("7", None),
        post("8", "Umbrella", days=40),
    ]
    d = demand_stats(
        postings,
        NOW,
        analysed_count=8,
        volume_by_query={"data analyst": 1834, "bi analyst": 210},
    )
    assert d.relevant_count == 8
    assert d.distinct_employers == 4
    assert [(e.name, e.count) for e in d.top_employers] == [
        ("Acme", 3),
        ("Globex", 2),
        ("Initech", 1),
        ("Umbrella", 1),
    ]
    assert d.top_employers[0].evidence_ids == ["1", "2", "3"]
    assert d.top3_share == pytest.approx(6 / 8)
    assert d.fresh_volume == 7
    assert (d.market_volume, d.market_volume_query) == (1834, "data analyst")


def test_one_employer_posting_everything() -> None:
    d = demand_stats([post(str(i), "MegaCorp") for i in range(40)], NOW, analysed_count=40)
    assert d.distinct_employers == 1
    assert d.top3_share == 1.0
    assert d.market_volume is None


def test_demand_with_nothing() -> None:
    d = demand_stats([], NOW, analysed_count=0)
    assert d.relevant_count == 0
    assert d.top3_share == 0.0
    assert d.top_employers == []


def test_count_values_mix() -> None:
    items = count_values({"a": "senior", "b": "Senior", "c": "junior", "d": None, "e": "  "})
    assert [(i.name, i.count, i.share) for i in items] == [
        ("senior", 2, 0.4),
        ("junior", 1, 0.2),
    ]
    assert items[0].evidence_ids == ["a", "b"]
