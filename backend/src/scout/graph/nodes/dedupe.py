"""Remove duplicate postings and mark the ones whose titles plainly match the role."""

from __future__ import annotations

from langgraph.runtime import Runtime

from scout.graph.deps import ScoutContext
from scout.graph.nodes import Update
from scout.graph.state import ScoutState


async def dedupe_and_filter(state: ScoutState, *, runtime: Runtime[ScoutContext]) -> Update:
    # Stub until F2.1.
    return {"deduped_postings": list(state.get("postings") or []), "prefilter_relevant_ids": []}
