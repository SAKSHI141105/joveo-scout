"""Compute every number in the brief, in Python."""

from __future__ import annotations

from langgraph.runtime import Runtime

from scout.graph.deps import ScoutContext
from scout.graph.nodes import Update
from scout.graph.state import ScoutState


async def compute_stats(state: ScoutState, *, runtime: Runtime[ScoutContext]) -> Update:
    # Stub until F2.4.
    return {}
