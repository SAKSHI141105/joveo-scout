"""Pause the run and ask the user the clarifying questions (human in the loop)."""

from __future__ import annotations

from langgraph.runtime import Runtime

from scout.graph.deps import ScoutContext
from scout.graph.nodes import Update
from scout.graph.state import ScoutState


async def ask_user(state: ScoutState, *, runtime: Runtime[ScoutContext]) -> Update:
    # Stub until F1.4.
    return {"clarify_rounds": state.get("clarify_rounds", 0) + 1, "request_clear": True}
