"""Compute every number in the brief, in Python."""

from __future__ import annotations

from datetime import UTC, datetime

from langgraph.runtime import Runtime

from scout.analysis.salary import salary_stats
from scout.analysis.skills import count_skills
from scout.analysis.stats import count_values, demand_stats, recency_stats
from scout.domain.analysis import MarketStats, MergedAnalysis
from scout.domain.models import ADZUNA_COUNTRIES, Posting
from scout.graph.deps import ScoutContext
from scout.graph.nodes import Update
from scout.graph.state import ScoutState

TOP_SKILLS = 15
TOP_TITLES = 10


def build_stats(
    postings: list[Posting],
    merged: MergedAnalysis,
    *,
    currency: str,
    volume_by_query: dict[str, int],
    now: datetime,
    min_disclosed: int = 5,
    outlier_factor: float = 5.0,
    fresh_days: int = 30,
) -> MarketStats:
    by_id = {p.id: p for p in postings}
    relevant = [by_id[pid] for pid in merged.relevant_ids if pid in by_id]
    relevant_ids = [p.id for p in relevant]
    return MarketStats(
        relevant_ids=relevant_ids,
        demand=demand_stats(
            relevant,
            now,
            analysed_count=len(merged.analysed_ids),
            volume_by_query=volume_by_query,
            fresh_days=fresh_days,
        ),
        salary=salary_stats(
            relevant,
            currency,
            merged.salary_period_by_posting,
            min_disclosed=min_disclosed,
            outlier_factor=outlier_factor,
        ),
        recency=recency_stats(relevant, now, fresh_days),
        skills=count_skills(
            {pid: merged.skills_by_posting.get(pid, []) for pid in relevant_ids}, top=TOP_SKILLS
        ),
        titles=count_values({p.id: p.title for p in relevant}, top=TOP_TITLES),
        seniority_mix=count_values(
            {pid: merged.seniority_by_posting.get(pid) for pid in relevant_ids}
        ),
        work_mode_mix=count_values(
            {pid: merged.work_mode_by_posting.get(pid) for pid in relevant_ids}
        ),
    )


async def compute_stats(state: ScoutState, *, runtime: Runtime[ScoutContext]) -> Update:
    settings = runtime.context.settings
    plan = state.get("search_plan")
    country = plan.country_code if plan else ""
    currency = ADZUNA_COUNTRIES.get(country.lower(), "")
    stats = build_stats(
        state.get("deduped_postings") or [],
        state.get("merged_analysis") or MergedAnalysis(),
        currency=currency,
        volume_by_query=state.get("volume_by_query") or {},
        now=datetime.now(UTC),
        min_disclosed=settings.min_disclosed_salaries,
        outlier_factor=settings.salary_outlier_factor,
        fresh_days=settings.fresh_days,
    )
    return {"stats": stats}
