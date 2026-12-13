"""Remove duplicate postings and mark the ones whose titles plainly match the role."""

from __future__ import annotations

from langgraph.runtime import Runtime

from scout.analysis.dedupe import dedupe, prefilter_ids
from scout.graph.deps import ScoutContext
from scout.graph.nodes import Update
from scout.graph.state import ScoutState


async def dedupe_and_filter(state: ScoutState, *, runtime: Runtime[ScoutContext]) -> Update:
    result = dedupe(state.get("postings") or [])
    plan = state.get("search_plan")
    variants = plan.title_variants if plan else []
    return {
        "deduped_postings": result.unique,
        "prefilter_relevant_ids": prefilter_ids(result.unique, variants),
        "duplicates_removed": result.duplicate_ids + result.duplicate_content,
    }
