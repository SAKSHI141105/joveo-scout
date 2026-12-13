"""Turn the parsed request into a search plan, and optionally ask the user to approve it."""

from __future__ import annotations

import json

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.runtime import Runtime

from scout.domain.models import ParsedRequest, SearchPlan
from scout.graph.deps import ScoutContext
from scout.graph.nodes import Update
from scout.graph.prompts import load
from scout.graph.state import ScoutState
from scout.logging import get_logger
from scout.ports.llm import StructuredOutputError

log = get_logger(__name__)

MAX_VARIANTS = 5


def default_plan(parsed: ParsedRequest) -> SearchPlan:
    return SearchPlan(
        title_variants=[parsed.role],
        location=parsed.location,
        country_code=parsed.country_code or "",
    )


def tidy_plan(plan: SearchPlan, parsed: ParsedRequest) -> SearchPlan:
    """Code owns the parts the model must not change: the country, and the role first."""
    variants: list[str] = []
    for title in [parsed.role, *plan.title_variants]:
        clean = " ".join(title.split())
        if clean and clean.lower() not in {v.lower() for v in variants}:
            variants.append(clean)
    return plan.model_copy(
        update={
            "title_variants": variants[:MAX_VARIANTS],
            "location": plan.location.strip() or parsed.location,
            "country_code": parsed.country_code or plan.country_code,
        }
    )


async def plan_search(state: ScoutState, *, runtime: Runtime[ScoutContext]) -> Update:
    parsed = state["parsed_request"]
    payload = {
        "parsed_request": parsed.model_dump(),
        "assumptions": state.get("assumptions") or [],
    }
    messages = [
        SystemMessage(content=load("plan")),
        HumanMessage(content=f"<input>{json.dumps(payload, ensure_ascii=False)}</input>"),
    ]
    update: Update = {}
    try:
        result = await runtime.context.models.structured(SearchPlan, messages, task="plan")
        plan = tidy_plan(result.value, parsed)
        update["run_notes"] = result.notes
    except StructuredOutputError as exc:
        log.warning("plan fell back to the default: %s", exc)
        plan = default_plan(parsed)
        update["run_notes"] = [
            "The search plan used only the role title, because the language model was "
            "unavailable to suggest similar titles."
        ]
    needs_approval = state.get(
        "require_plan_approval", runtime.context.settings.require_plan_approval
    )
    update.update(search_plan=plan, plan_approved=not needs_approval)
    return update


async def approve_plan(state: ScoutState, *, runtime: Runtime[ScoutContext]) -> Update:
    # Stub until E3.
    return {"plan_approved": True}
