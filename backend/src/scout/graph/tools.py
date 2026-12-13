"""The agent's tool: one live job search.

The model chooses the arguments. The tool writes the full postings straight into graph state
and returns only a short summary to the model, so 50 job ads never fill its context window.
"""

from __future__ import annotations

import json
from typing import Annotated, Any, cast

from langchain_core.messages import ToolMessage
from langchain_core.tools import InjectedToolCallId, tool
from langgraph.prebuilt import InjectedState
from langgraph.runtime import get_runtime
from langgraph.types import Command
from pydantic import Field

from scout.domain.models import JobQuery
from scout.graph.deps import ScoutContext
from scout.graph.state import ScoutState
from scout.ports.jobs import JobsProviderError

SAMPLE_TITLES = 5

FRIENDLY_ERRORS = {
    "rate_limited": "The jobs API rate limit was hit, even after retrying. Make fewer searches.",
    "timeout": "The jobs API did not answer in time, even after retrying.",
    "server_error": "The jobs API had a server error, even after retrying.",
    "bad_response": "The jobs API sent an unreadable response, even after retrying.",
    "auth": "The jobs API rejected the keys. Stop searching.",
    "bad_request": "The jobs API rejected this search.",
    "budget_exhausted": "The search budget for this run is used up. Stop searching.",
}


def query_key(what: str, where: str, days: int) -> str:
    return f"{what.strip().lower()} | {where.strip().lower()} | {days}d"


@tool
async def search_jobs(
    what: Annotated[str, Field(description="Job title keywords, e.g. 'data analyst'.")],
    where: Annotated[str, Field(description="Location, e.g. 'Bangalore'. Empty for the plan's.")],
    state_in: Annotated[Any, InjectedState],  # injected, hidden from the model
    call_id: Annotated[str, InjectedToolCallId],
    page: Annotated[int, Field(ge=1, le=10, description="Results page, 1-based.")] = 1,
    max_days_old: Annotated[
        int | None, Field(ge=1, le=120, description="Only postings this new. Default: the plan's.")
    ] = None,
) -> Command[Any]:
    """Search live job postings. Returns how many came back, how many are new to this run,
    how many exist in total, a few sample titles and the searches left."""
    # State and context are injected rather than typed as ToolRuntime, because pydantic would
    # otherwise try to validate our context's Protocol fields.
    state = cast(ScoutState, state_in)
    ctx = get_runtime(ScoutContext).context
    plan = state["search_plan"]
    where = where.strip() or plan.location
    max_days_old = max_days_old or plan.max_days_old
    used = state.get("fetch_calls", 0)
    budget = ctx.settings.adzuna_max_calls_per_run
    label = f"{what} | {where} | page {page} | last {max_days_old} days"

    def reply(content: str, **update: Any) -> Command[Any]:
        return Command(
            update={"messages": [ToolMessage(content=content, tool_call_id=call_id)], **update}
        )

    if used >= budget:
        return reply(FRIENDLY_ERRORS["budget_exhausted"])
    query = JobQuery(
        what=what, where=where, country=plan.country_code, page=page, max_days_old=max_days_old
    )
    try:
        result = await ctx.jobs.search(query)
    except JobsProviderError as exc:
        note = f"Search '{label}' failed: {FRIENDLY_ERRORS.get(exc.kind, 'error')} ({exc})"
        return reply(
            json.dumps({"error": FRIENDLY_ERRORS.get(exc.kind, str(exc))}),
            fetch_errors=[note],
            fetch_calls=0 if exc.kind == "budget_exhausted" else 1,
        )

    seen = {p.id for p in state.get("postings") or []}
    new = [p for p in result.postings if p.id not in seen]
    summary = {
        "returned": len(result.postings),
        "new_unique": len({p.id for p in new}),
        "total_available": result.total_available,
        "sample_titles": [p.title for p in result.postings[:SAMPLE_TITLES]],
        "searches_left": max(0, budget - used - 1),
    }
    update: dict[str, Any] = {
        "postings": result.postings,
        "fetch_calls": 1,
        "searches": [label],
    }
    if page == 1 and result.total_available is not None:
        update["volume_by_query"] = {query_key(what, where, max_days_old): result.total_available}
    return reply(json.dumps(summary, ensure_ascii=False), **update)


TOOLS = [search_jobs]
