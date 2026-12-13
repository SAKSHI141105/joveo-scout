"""The tool-calling agent that decides which searches to run.

Guards: it never lets the model request more searches than the run's budget or the
per-round cap allows. Extra tool calls are trimmed before they reach the ToolNode, so every
tool call in the history always gets an answer.
"""

from __future__ import annotations

import json
import uuid
from typing import Any

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.runtime import Runtime

from scout.graph.deps import ScoutContext
from scout.graph.nodes import Update
from scout.graph.prompts import load
from scout.graph.state import ScoutState
from scout.graph.tools import TOOLS
from scout.logging import get_logger

log = get_logger(__name__)


def plan_message(state: ScoutState, budget_left: int) -> HumanMessage:
    plan = state["search_plan"]
    payload = {"plan": plan.model_dump(), "searches_left": budget_left}
    return HumanMessage(content=f"<plan>{json.dumps(payload, ensure_ascii=False)}</plan>")


def calls_this_round(messages: list[AnyMessage]) -> int:
    """Tool results since the latest instruction (the plan or a broaden note)."""
    count = 0
    for message in reversed(messages):
        if isinstance(message, HumanMessage):
            break
        if isinstance(message, ToolMessage):
            count += 1
    return count


def starter_calls(state: ScoutState, limit: int) -> AIMessage:
    """Used when the model will not call the tool at all: page 1 of each title variant."""
    plan = state["search_plan"]
    calls: list[Any] = [
        {
            "name": "search_jobs",
            "args": {"what": title, "where": plan.location, "max_days_old": plan.max_days_old},
            "id": f"auto_{uuid.uuid4().hex[:8]}",
            "type": "tool_call",
        }
        for title in plan.title_variants[:limit]
    ]
    return AIMessage(content="", tool_calls=calls)


def trim(message: AIMessage, limit: int) -> AIMessage:
    kwargs = {
        k: v
        for k, v in message.additional_kwargs.items()
        if k not in ("tool_calls", "function_call")
    }
    return message.model_copy(
        update={"tool_calls": message.tool_calls[:limit], "additional_kwargs": kwargs}
    )


async def fetch_agent(state: ScoutState, *, runtime: Runtime[ScoutContext]) -> Update:
    settings = runtime.context.settings
    history = list(state.get("messages") or [])
    budget_left = settings.adzuna_max_calls_per_run - state.get("fetch_calls", 0)
    update: Update = {"messages": []}
    if not history:
        first = plan_message(state, budget_left)
        history.append(first)
        update["messages"].append(first)

    allowed = min(budget_left, settings.max_tool_calls_per_round - calls_this_round(history))
    if allowed <= 0:
        reason = "search budget used up" if budget_left <= 0 else "search limit for this round"
        update["run_notes"] = [f"Stopped searching: {reason}."]
        return update

    try:
        model = runtime.context.models.with_tools(TOOLS)
        reply = await model.ainvoke([SystemMessage(content=load("fetch")), *history])
    except Exception as exc:
        log.warning("fetch agent model failed: %s", exc)
        update["fetch_errors"] = [f"The search agent's model failed: {type(exc).__name__}"]
        if state.get("searches"):
            update["run_notes"] = ["Searching stopped early because the language model failed."]
        else:
            update["run_notes"] = ["The search model failed, so the plan's titles were searched."]
            update["messages"].append(starter_calls(state, allowed))
        return update
    if not isinstance(reply, AIMessage):
        reply = AIMessage(content=str(getattr(reply, "content", "")))

    if not reply.tool_calls and not state.get("searches"):
        # The model must search at least once; do the obvious searches for it.
        update["run_notes"] = ["The model did not search, so the plan's titles were searched."]
        update["messages"].append(starter_calls(state, allowed))
        return update
    if len(reply.tool_calls) > allowed:
        update["run_notes"] = [
            f"Trimmed {len(reply.tool_calls) - allowed} extra searches to stay within limits."
        ]
        reply = trim(reply, allowed)
    update["messages"].append(reply)
    return update
