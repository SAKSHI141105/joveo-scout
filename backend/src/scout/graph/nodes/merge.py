"""Combine parallel batch results and merge skill synonyms into canonical names."""

from __future__ import annotations

from langgraph.runtime import Runtime

from scout.graph.deps import ScoutContext
from scout.graph.nodes import Update
from scout.graph.state import ScoutState


async def merge_analysis(state: ScoutState, *, runtime: Runtime[ScoutContext]) -> Update:
    # Stub until F2.5.
    return {}
