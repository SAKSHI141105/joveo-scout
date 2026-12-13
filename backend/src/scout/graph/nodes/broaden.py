"""Widen the search plan when too few relevant postings came back.

Attempt 1 widens titles and the date range; attempt 2 widens the location. Each change is
written to broaden_history and run notes so the brief says exactly how far it reached.
"""

from __future__ import annotations

import json

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.runtime import Runtime
from pydantic import BaseModel, Field

from scout.domain.models import SearchPlan
from scout.graph.deps import ScoutContext
from scout.graph.nodes import Update
from scout.graph.prompts import load
from scout.graph.state import ScoutState
from scout.logging import get_logger
from scout.ports.llm import StructuredOutputError

log = get_logger(__name__)

WIDER_DAYS = 120
MAX_VARIANTS = 8


class BroadenStep(BaseModel):
    title_variants: list[str] = Field(min_length=1, max_length=MAX_VARIANTS)
    location: str
    reason: str


def fallback_step(plan: SearchPlan, attempt: int) -> BroadenStep:
    if attempt == 1:
        return BroadenStep(
            title_variants=plan.title_variants,
            location=plan.location,
            reason="Looked further back in time.",
        )
    return BroadenStep(
        title_variants=plan.title_variants,
        location="",
        reason="Searched the whole country instead of one place.",
    )


def apply_step(plan: SearchPlan, step: BroadenStep, attempt: int) -> SearchPlan:
    variants: list[str] = []
    for title in [*plan.title_variants, *step.title_variants]:
        clean = " ".join(title.split())
        if clean and clean.lower() not in {v.lower() for v in variants}:
            variants.append(clean)
    location = plan.location if attempt == 1 else step.location.strip()
    return plan.model_copy(
        update={
            "title_variants": variants[:MAX_VARIANTS],
            "location": location,
            "max_days_old": max(plan.max_days_old, WIDER_DAYS),
        }
    )


def where_label(plan: SearchPlan) -> str:
    return plan.location or f"the whole country ({plan.country_code})"


async def broaden_search(state: ScoutState, *, runtime: Runtime[ScoutContext]) -> Update:
    plan = state["search_plan"]
    attempt = state.get("retry_count", 0) + 1
    found = len(state.get("prefilter_relevant_ids") or [])
    payload = {
        "request": state["parsed_request"].model_dump(),
        "current_plan": plan.model_dump(),
        "attempt": attempt,
        "matching_postings_found": found,
    }
    messages = [
        SystemMessage(content=load("broaden")),
        HumanMessage(content=f"<input>{json.dumps(payload, ensure_ascii=False)}</input>"),
    ]
    notes: list[str] = []
    try:
        result = await runtime.context.models.structured(BroadenStep, messages, task="broaden")
        step = result.value
        notes.extend(result.notes)
    except StructuredOutputError as exc:
        log.warning("broaden fell back to a fixed step: %s", exc)
        step = fallback_step(plan, attempt)

    new_plan = apply_step(plan, step, attempt)
    change = (
        f"Broaden {attempt}: {found} matching postings were too few. {step.reason} "
        f"Now searching [{', '.join(new_plan.title_variants)}] in {where_label(new_plan)}, "
        f"last {new_plan.max_days_old} days."
    )
    budget_left = runtime.context.settings.adzuna_max_calls_per_run - state.get("fetch_calls", 0)
    instruction = HumanMessage(
        content="<plan>"
        + json.dumps(
            {
                "note": "The plan was widened. Search with the new plan.",
                "plan": new_plan.model_dump(),
                "searches_left": budget_left,
            },
            ensure_ascii=False,
        )
        + "</plan>"
    )
    update: Update = {
        "retry_count": attempt,
        "search_plan": new_plan,
        "broaden_history": [change],
        "messages": [instruction],
        "run_notes": [*notes, change],
    }
    if attempt >= 2 and new_plan.location != plan.location:
        update["assumptions"] = [
            f"The search was widened from {where_label(plan)} to {where_label(new_plan)} "
            "because too few postings were found, so figures describe the wider area."
        ]
    return update
