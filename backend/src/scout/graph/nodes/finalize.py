"""Assemble the final brief, or a clear explanation when the run had to stop early."""

from __future__ import annotations

from langgraph.runtime import Runtime

from scout.graph.deps import ScoutContext
from scout.graph.nodes import Update
from scout.graph.state import ScoutState


async def finalize(state: ScoutState, *, runtime: Runtime[ScoutContext]) -> Update:
    # Stub until F2.6.
    return {}
