"""Server-sent events: turn a graph run into a stream of small, readable events.

Event types: run_started, node_finished, tool_call, interrupt, done, error, heartbeat.
A heartbeat goes out after 15 quiet seconds so proxies keep the connection open.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Any

from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableConfig

from scout.graph.builder import ScoutGraph
from scout.graph.deps import ScoutContext
from scout.logging import get_logger

log = get_logger(__name__)

HEARTBEAT_SECONDS = 15.0


def encode(event: str, data: Any) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n"


def _plural(n: int, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def summarise(node: str, update: dict[str, Any] | None) -> str:
    """One plain line per finished step, for the progress timeline."""
    u = update or {}
    if node == "intake_parse" and (parsed := u.get("parsed_request")):
        return f"Read the request as {parsed.role} in {parsed.location}."
    if node == "clarity_check":
        if u.get("stop_reason"):
            return "The request cannot be run as it stands."
        if u.get("request_clear"):
            return "The request is clear."
        asked = len(u.get("clarification_questions") or [])
        return f"A few questions first: {_plural(asked, 'question')}."
    if node == "ask_user":
        return "Answers received."
    if node == "plan_search" and (plan := u.get("search_plan")):
        return f"Search plan: {plan.describe()}."
    if node == "approve_plan":
        if u.get("stop_reason"):
            return "Stopped at the search plan."
        return "Plan approved."
    if node == "tools":
        return f"Searched the job board ({_plural(len(u.get('postings') or []), 'posting')} back)."
    if node == "dedupe_and_filter":
        unique = len(u.get("deduped_postings") or [])
        removed = u.get("duplicates_removed", 0)
        return f"{_plural(unique, 'unique posting')}, {removed} duplicates removed."
    if node == "sufficiency_check":
        if u.get("sufficiency") == "broaden":
            return "Too few matching postings, widening the search."
        return f"Analysing {_plural(len(u.get('analysis_queue') or []), 'posting')}."
    if node == "broaden_search":
        history = u.get("broaden_history") or []
        return history[-1] if history else "Widened the search."
    if node == "analyse_batch":
        results = u.get("batch_results") or []
        done = sum(len(r.posting_ids) for r in results if not r.failed)
        return f"Read a batch of {_plural(done, 'posting')}."
    if node == "merge_analysis" and (merged := u.get("merged_analysis")):
        return f"{_plural(len(merged.relevant_ids), 'relevant posting')} found."
    if node == "compute_stats":
        return "Computed demand, pay and skills."
    if node == "write_brief":
        return "Drafted the wording."
    if node == "validate_brief":
        return "Wording checked." if u.get("brief_valid") else "Wording rejected, trying once more."
    if node == "finalize":
        return "Brief ready."
    return node.replace("_", " ").capitalize() + "."


def tool_calls(update: dict[str, Any] | None) -> list[dict[str, Any]]:
    """The searches the model chose, as plain arguments."""
    calls: list[dict[str, Any]] = []
    for message in (update or {}).get("messages") or []:
        if isinstance(message, AIMessage):
            calls.extend({"name": c["name"], "args": c["args"]} for c in message.tool_calls)
    return calls


async def run_events(
    graph: ScoutGraph, payload: Any, config: RunnableConfig, ctx: ScoutContext
) -> AsyncIterator[tuple[str, Any]]:
    """Stream (event, data) pairs for one leg of a run, ending at a pause, the end or an error."""
    async for mode, chunk in graph.astream(
        payload, config, context=ctx, stream_mode=["updates", "custom"]
    ):
        if mode == "custom":
            yield "progress", chunk
            continue
        if not isinstance(chunk, dict):
            continue
        for node, update in chunk.items():
            if node == "__interrupt__":
                continue
            update_dict = update if isinstance(update, dict) else {}
            yield "node_finished", {"node": node, "summary": summarise(node, update_dict)}
            for call in tool_calls(update_dict):
                yield "tool_call", call
    snapshot = await graph.aget_state(config)
    if snapshot.interrupts:
        pending = snapshot.interrupts[0]
        yield "interrupt", {"id": pending.id, "value": pending.value}
        return
    values = snapshot.values
    brief = values.get("brief")
    yield (
        "done",
        {
            "status": "stopped" if values.get("stop_reason") else "done",
            "brief": brief.model_dump(mode="json") if brief else None,
            "markdown": values.get("brief_markdown"),
        },
    )


async def with_heartbeat(
    events: AsyncIterator[tuple[str, Any]], every: float = HEARTBEAT_SECONDS
) -> AsyncIterator[str]:
    """Encode events, adding a heartbeat whenever nothing has been sent for ``every`` seconds."""
    queue: asyncio.Queue[tuple[str, Any] | None] = asyncio.Queue()

    async def pump() -> None:
        try:
            async for item in events:
                await queue.put(item)
        except Exception as exc:  # surface any failure as an event, never a broken stream
            log.exception("run failed")
            await queue.put(("error", {"message": f"The run failed: {type(exc).__name__}."}))
        finally:
            await queue.put(None)

    task = asyncio.create_task(pump())
    try:
        while True:
            try:
                item = await asyncio.wait_for(queue.get(), timeout=every)
            except TimeoutError:
                yield encode("heartbeat", {})
                continue
            if item is None:
                break
            yield encode(*item)
    finally:
        if not task.done():
            task.cancel()
