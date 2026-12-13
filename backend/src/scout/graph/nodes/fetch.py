"""The tool-calling agent that decides which searches to run."""

from __future__ import annotations

from langgraph.runtime import Runtime

from scout.graph.deps import ScoutContext
from scout.graph.nodes import Update
from scout.graph.state import ScoutState


async def fetch_agent(state: ScoutState, *, runtime: Runtime[ScoutContext]) -> Update:
    # Stub until F1.6: asks for no tool calls, so the loop ends at once.
    return {}
