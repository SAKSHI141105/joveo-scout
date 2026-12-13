"""Compute every number in the brief, in Python."""

from __future__ import annotations

from datetime import UTC, datetime

from langgraph.runtime import Runtime

from scout.analysis.salary import convert_salary, salary_stats
from scout.analysis.seeker import seeker_stats
from scout.analysis.skills import count_skills
from scout.analysis.stats import count_values, demand_stats, recency_stats
from scout.domain.analysis import MarketStats, MergedAnalysis
from scout.domain.models import ADZUNA_COUNTRIES, Posting
from scout.graph.deps import ScoutContext
from scout.graph.nodes import Update
from scout.graph.state import ScoutState
from scout.logging import get_logger
from scout.ports.fx import FxError

log = get_logger(__name__)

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
    recency = recency_stats(relevant, now, fresh_days)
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
        recency=recency,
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
        seeker=seeker_stats(relevant, merged.seniority_by_posting, recency.stale_ids),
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
    update: Update = {}
    target = state.get("display_currency")
    if target and currency and target != currency:
        stats, notes = await convert(stats, target, runtime)
        update.update(notes)
    update["stats"] = stats
    return update


def rate_text(rate: float) -> str:
    """Four significant figures, enough to check by hand: 0.01185, 83.42, 1.082."""
    return f"{rate:.4g}"


async def convert(
    stats: MarketStats, target: str, runtime: Runtime[ScoutContext]
) -> tuple[MarketStats, Update]:
    native = stats.salary.currency
    fx = runtime.context.fx
    keep = f"Salaries stay in {native}, the currency the postings use"
    if fx is None:
        return stats, {"run_notes": [f"{keep}, because currency conversion is turned off."]}
    try:
        quote = await fx.rate(native, target)
    except FxError as exc:
        log.warning("fx failed: %s", exc)
        return stats, {"run_notes": [f"{keep}, because no exchange rate was available: {exc}"]}
    salary = convert_salary(stats.salary, quote.rate, target, quote.date, quote.source)
    note = (
        f"Salaries were converted from {native} to {target} at 1 {native} = "
        f"{rate_text(quote.rate)} {target}, the rate published on {quote.date} by {quote.source}. "
        f"Salaries in postings.json stay in {native}."
    )
    return stats.model_copy(update={"salary": salary}), {"assumptions": [note]}
