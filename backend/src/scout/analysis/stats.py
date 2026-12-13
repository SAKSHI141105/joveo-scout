"""Demand, recency and mix figures, all computed in Python from the relevant postings."""

from __future__ import annotations

import statistics
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime

from scout.domain.analysis import CountItem, DemandStats, RecencyStats
from scout.domain.models import Posting


def age_days(posting: Posting, now: datetime) -> float | None:
    if posting.created_at is None:
        return None
    created = posting.created_at
    if created.tzinfo is None:
        created = created.replace(tzinfo=UTC)
    return max(0.0, (now - created).total_seconds() / 86_400)


def recency_stats(postings: Iterable[Posting], now: datetime, fresh_days: int = 30) -> RecencyStats:
    """Shares are over postings that carry a date. Undated postings are left out, not guessed."""
    ages = [(p.id, a) for p in postings if (a := age_days(p, now)) is not None]
    if not ages:
        return RecencyStats()
    n = len(ages)
    fresh = [pid for pid, a in ages if a <= fresh_days]
    stale = [pid for pid, a in ages if a > fresh_days]
    return RecencyStats(
        n_dated=n,
        median_age_days=statistics.median(a for _, a in ages),
        share_7d=sum(1 for _, a in ages if a <= 7) / n,
        share_30d=len(fresh) / n,
        stale_share=len(stale) / n,
        fresh_ids=fresh,
        stale_ids=stale,
    )


def count_values(
    values_by_posting: Mapping[str, str | None], top: int | None = None
) -> list[CountItem]:
    """Count one value per posting (seniority, work mode, title). None is skipped.

    Values are grouped case-insensitively; the first spelling seen is shown.
    Share is over every posting passed in. Sorted by count, then name.
    """
    total = len(values_by_posting)
    shown: dict[str, str] = {}
    evidence: dict[str, list[str]] = {}
    for pid, value in values_by_posting.items():
        if not value or not value.strip():
            continue
        k = " ".join(value.lower().split())
        shown.setdefault(k, " ".join(value.split()))
        evidence.setdefault(k, []).append(pid)
    items = [
        CountItem(name=shown[k], count=len(ids), share=len(ids) / total, evidence_ids=ids)
        for k, ids in evidence.items()
    ]
    items.sort(key=lambda i: (-i.count, i.name.lower()))
    return items[:top] if top is not None else items


def demand_stats(
    postings: list[Posting],
    now: datetime,
    *,
    analysed_count: int,
    volume_by_query: Mapping[str, int] | None = None,
    fresh_days: int = 30,
    top: int = 5,
) -> DemandStats:
    """Employers are grouped case-insensitively; a posting with no company is not an employer.

    ``market_volume`` is the largest total Adzuna reported for one search, a floor on how many
    ads exist, since totals from overlapping searches cannot be added.
    """
    employers = count_values({p.id: p.company for p in postings})
    relevant = len(postings)
    top3 = sum(item.count for item in employers[:3])
    fresh = sum(1 for p in postings if (a := age_days(p, now)) is not None and a <= fresh_days)
    volume_query, volume = None, None
    if volume_by_query:
        volume_query, volume = max(volume_by_query.items(), key=lambda kv: (kv[1], kv[0]))
    return DemandStats(
        relevant_count=relevant,
        analysed_count=analysed_count,
        distinct_employers=len(employers),
        top_employers=employers[:top],
        top3_share=top3 / relevant if relevant else 0.0,
        fresh_volume=fresh,
        market_volume=volume,
        market_volume_query=volume_query,
    )
