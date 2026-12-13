"""Extract skills, seniority and work mode from one batch of postings. Runs in parallel."""

from __future__ import annotations

from langgraph.runtime import Runtime

from scout.domain.analysis import BatchResult
from scout.graph.deps import ScoutContext
from scout.graph.nodes import Update
from scout.graph.state import BatchInput


async def analyse_batch(batch: BatchInput, *, runtime: Runtime[ScoutContext]) -> Update:
    # Stub until F2.5.
    ids = [p.id for p in batch["postings"]]
    result = BatchResult(batch_id=batch["batch_id"], posting_ids=ids, items=[], failed=False)
    return {"batch_results": [result]}
