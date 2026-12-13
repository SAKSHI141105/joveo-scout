"""Turn the parsed request into a search plan, and optionally ask the user to approve it."""

from __future__ import annotations

from langgraph.runtime import Runtime

from scout.graph.deps import ScoutContext
from scout.graph.nodes import Update
from scout.graph.state import ScoutState


async def plan_search(state: ScoutState, *, runtime: Runtime[ScoutContext]) -> Update:
    # Stub until F1.6.
    return {"plan_approved": True}


async def approve_plan(state: ScoutState, *, runtime: Runtime[ScoutContext]) -> Update:
    # Stub until E3.
    return {"plan_approved": True}
