"""Decide whether there is enough data to analyse, or whether to broaden the search."""

from __future__ import annotations

from langgraph.runtime import Runtime

from scout.graph.deps import ScoutContext
from scout.graph.nodes import Update
from scout.graph.state import ScoutState


async def sufficiency_check(state: ScoutState, *, runtime: Runtime[ScoutContext]) -> Update:
    # Stub until F2.1.
    return {"sufficiency": "empty", "analysis_queue": [], "batch_size": 1}
