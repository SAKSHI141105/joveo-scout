"""Understand the request: parse it, then judge whether it is clear enough to search."""

from __future__ import annotations

from langgraph.runtime import Runtime

from scout.graph.deps import ScoutContext
from scout.graph.nodes import Update
from scout.graph.state import ScoutState


async def intake_parse(state: ScoutState, *, runtime: Runtime[ScoutContext]) -> Update:
    # Stub until F1.3.
    return {}


async def clarity_check(state: ScoutState, *, runtime: Runtime[ScoutContext]) -> Update:
    # Stub until F1.3: treats every request as clear.
    return {"request_clear": True}
