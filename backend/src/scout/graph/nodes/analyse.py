"""Extract skills, seniority and work mode from one batch of postings. Runs in parallel.

Each task gets only its Send payload, never the whole state. Posting text goes to the model
inside <posting> blocks with angle brackets escaped, so an employer's text cannot close the
block and pose as instructions.
"""

from __future__ import annotations

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.runtime import Runtime

from scout.domain.analysis import BatchExtraction, BatchResult, PostingExtraction
from scout.domain.models import Posting
from scout.graph.deps import ScoutContext
from scout.graph.nodes import Update
from scout.graph.prompts import load
from scout.graph.state import BatchInput
from scout.logging import get_logger
from scout.ports.llm import StructuredOutputError

log = get_logger(__name__)

SNIPPET_CHARS = 600
MAX_SKILLS = 15


def _escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def render_posting(p: Posting) -> str:
    snippet = " ".join(p.snippet.split())[:SNIPPET_CHARS]
    lines = [
        f"title: {_escape(p.title)}",
        f"company: {_escape(p.company or 'not given')}",
        f"location: {_escape(p.location or 'not given')}",
        f"text: {_escape(snippet)}",
    ]
    return f'<posting id="{_escape(p.id)}">\n' + "\n".join(lines) + "\n</posting>"


def build_messages(role: str, postings: list[Posting]) -> list[SystemMessage | HumanMessage]:
    body = "\n\n".join(render_posting(p) for p in postings)
    return [
        SystemMessage(content=load("analyse")),
        HumanMessage(content=f"Requested role: {_escape(role)}\n\n{body}"),
    ]


def clean_items(items: list[PostingExtraction], ids: list[str]) -> list[PostingExtraction]:
    """Keep one item per posting we sent, in batch order. Unknown ids are dropped."""
    wanted = set(ids)
    first: dict[str, PostingExtraction] = {}
    for item in items:
        if item.posting_id in wanted and item.posting_id not in first:
            skills = [s.strip() for s in item.skills if s and s.strip()][:MAX_SKILLS]
            first[item.posting_id] = item.model_copy(update={"skills": skills})
    return [first[i] for i in ids if i in first]


async def _extract(
    ctx: ScoutContext, role: str, postings: list[Posting]
) -> tuple[list[PostingExtraction], list[str]]:
    result = await ctx.models.structured(
        BatchExtraction, build_messages(role, postings), task="analyse"
    )
    return clean_items(result.value.items, [p.id for p in postings]), result.notes


async def analyse_batch(batch: BatchInput, *, runtime: Runtime[ScoutContext]) -> Update:
    postings = batch["postings"]
    batch_id = batch["batch_id"]
    ids = [p.id for p in postings]
    try:
        items, notes = await _extract(runtime.context, batch["role"], postings)
        return {
            "batch_results": [BatchResult(batch_id=batch_id, posting_ids=ids, items=items)],
            "run_notes": notes,
        }
    except StructuredOutputError as exc:
        log.warning("batch %s failed whole, splitting once: %s", batch_id, exc)
        first_error = str(exc)

    # One retry as two halves: a batch can fail for being too long for the model.
    if len(postings) < 2:
        failed = BatchResult(
            batch_id=batch_id, posting_ids=ids, failed=True, error=first_error[:300]
        )
        return {"batch_results": [failed]}
    half = len(postings) // 2
    results: list[BatchResult] = []
    notes = []
    for part in (postings[:half], postings[half:]):
        part_ids = [p.id for p in part]
        try:
            items, part_notes = await _extract(runtime.context, batch["role"], part)
            results.append(BatchResult(batch_id=batch_id, posting_ids=part_ids, items=items))
            notes.extend(part_notes)
        except StructuredOutputError as exc:
            log.warning("half of batch %s failed: %s", batch_id, exc)
            results.append(
                BatchResult(
                    batch_id=batch_id, posting_ids=part_ids, failed=True, error=str(exc)[:300]
                )
            )
    return {"batch_results": results, "run_notes": notes}
