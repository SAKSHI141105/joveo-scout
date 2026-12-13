"""Widen the search plan when too few relevant postings came back."""

from __future__ import annotations

from langgraph.runtime import Runtime

from scout.graph.deps import ScoutContext
from scout.graph.nodes import Update
from scout.graph.state import ScoutState


async def broaden_search(state: ScoutState, *, runtime: Runtime[ScoutContext]) -> Update:
    # Stub until F2.1.
    return {"retry_count": state.get("retry_count", 0) + 1}
