"""Write the brief's wording with placeholders, then check it before it is accepted."""

from __future__ import annotations

from langgraph.runtime import Runtime

from scout.graph.deps import ScoutContext
from scout.graph.nodes import Update
from scout.graph.state import ScoutState


async def write_brief(state: ScoutState, *, runtime: Runtime[ScoutContext]) -> Update:
    # Stub until F2.6.
    return {"brief_attempts": state.get("brief_attempts", 0) + 1}


async def validate_brief(state: ScoutState, *, runtime: Runtime[ScoutContext]) -> Update:
    # Stub until F2.6.
    return {"brief_valid": True}
