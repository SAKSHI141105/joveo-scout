"""Conditional edges. Each one reads only state, so it is a pure function and easy to test.

Nodes record their decisions in state (for example `request_clear`, `sufficiency`) using the
settings they get from the runtime context. Routing then just follows those decisions.
"""

from __future__ import annotations

from typing import Literal

from langchain_core.messages import AIMessage
from langgraph.types import Send

from scout.analysis.batching import make_batches
from scout.graph.state import BatchInput, ScoutState


def route_after_clarity(state: ScoutState) -> Literal["ask_user", "plan_search", "finalize"]:
    """Clarify or skip: one of the two decisions the assessment requires."""
    if state.get("stop_reason"):
        return "finalize"
    if state.get("request_clear"):
        return "plan_search"
    return "ask_user"


def route_after_plan(state: ScoutState) -> Literal["approve_plan", "fetch_agent"]:
    return "fetch_agent" if state.get("plan_approved") else "approve_plan"


def route_after_approval(state: ScoutState) -> Literal["fetch_agent", "finalize"]:
    if state.get("stop_reason"):
        return "finalize"
    return "fetch_agent"


def route_after_fetch(state: ScoutState) -> Literal["tools", "dedupe_and_filter"]:
    """Keep calling the tool while the model asks for it.

    fetch_agent already trims tool calls to the remaining budget, so if the last message
    still has tool calls they are allowed to run.
    """
    messages = state.get("messages") or []
    last = messages[-1] if messages else None
    if isinstance(last, AIMessage) and last.tool_calls:
        return "tools"
    return "dedupe_and_filter"


def route_after_sufficiency(state: ScoutState) -> str | list[Send]:
    """Enough data or broaden: the second required decision. "Enough" fans out to batches."""
    decision = state.get("sufficiency", "empty")
    if decision == "broaden":
        return "broaden_search"
    queue = state.get("analysis_queue") or []
    if decision == "empty" or not queue:
        return "merge_analysis"
    batches = make_batches(queue, state.get("batch_size") or len(queue))
    role = state["parsed_request"].role if state.get("parsed_request") else ""
    return [
        Send(
            "analyse_batch",
            BatchInput(batch_id=i, total_batches=len(batches), role=role, postings=batch),
        )
        for i, batch in enumerate(batches)
    ]


def route_after_validate(state: ScoutState) -> Literal["write_brief", "finalize"]:
    return "finalize" if state.get("brief_valid", True) else "write_brief"
