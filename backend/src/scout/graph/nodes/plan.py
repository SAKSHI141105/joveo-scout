"""Turn the parsed request into a search plan, and optionally ask the user to approve it."""

from __future__ import annotations

import json
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.runtime import Runtime
from langgraph.types import interrupt
from pydantic import ValidationError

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


MAX_EDIT_ROUNDS = 3
MAX_TITLE_CHARS = 80
EDITABLE = ("title_variants", "location", "max_days_old", "target_postings")


def apply_edit(plan: SearchPlan, edit: Any) -> SearchPlan:
    """Apply the user's changes to the plan, or raise ValueError with a plain reason.

    Only the titles, the place, the date range and the target count can change. The country
    stays as code worked it out, because the job board is chosen by it.
    """
    if not isinstance(edit, dict):
        raise ValueError("The edit did not come through as a plan.")
    unknown = sorted(set(edit) - set(EDITABLE) - {"country_code"})
    if unknown:
        raise ValueError(f"These parts of the plan cannot be changed: {', '.join(unknown)}.")
    if "country_code" in edit and str(edit["country_code"]).lower() != plan.country_code:
        raise ValueError("The country cannot be changed here. Start a new run instead.")
    changes: dict[str, Any] = {k: edit[k] for k in EDITABLE if k in edit}
    if "title_variants" in changes:
        raw = changes["title_variants"]
        if not isinstance(raw, list) or not all(isinstance(t, str) for t in raw):
            raise ValueError("Job titles must be a list of words, like Data Analyst.")
        titles: list[str] = []
        for title in raw:
            clean = " ".join(title.split())
            if len(clean) > MAX_TITLE_CHARS:
                raise ValueError(f"A job title is too long: keep each under {MAX_TITLE_CHARS}.")
            if clean and clean.lower() not in {t.lower() for t in titles}:
                titles.append(clean)
        if not titles:
            raise ValueError("Keep at least one job title.")
        if len(titles) > MAX_VARIANTS:
            raise ValueError(f"Use at most {MAX_VARIANTS} job titles.")
        changes["title_variants"] = titles
    if "location" in changes:
        if not isinstance(changes["location"], str):
            raise ValueError("The location must be a place name.")
        changes["location"] = " ".join(changes["location"].split())
    try:
        return SearchPlan.model_validate(plan.model_dump() | changes)
    except ValidationError as exc:
        fields = sorted({str(e["loc"][0]) for e in exc.errors() if e["loc"]})
        hints = {
            "max_days_old": "the date range must be 1 to 120 days",
            "target_postings": "the target must be 10 to 600 postings",
        }
        reasons = [hints.get(f, f"{f} is not valid") for f in fields] or ["the plan is not valid"]
        raise ValueError(f"That edit was not used: {'; '.join(reasons)}.") from exc


def read_decision(answer: Any) -> tuple[str, Any]:
    """Accept {"decision": "approve" | "edit" | "cancel", "plan": {...}} or a bare word."""
    if isinstance(answer, str):
        return answer.strip().lower(), None
    if isinstance(answer, dict):
        return str(answer.get("decision", "")).strip().lower(), answer.get("plan")
    return "", None


async def approve_plan(state: ScoutState, *, runtime: Runtime[ScoutContext]) -> Update:
    """Show the plan and wait for approve, edit or cancel (the second human pause).

    A bad edit is shown again with the reason, up to MAX_EDIT_ROUNDS times. Each retry is a
    new interrupt() in the same node; on resume LangGraph replays earlier answers in order,
    so this loop must stay free of side effects.
    """
    plan = state["search_plan"]
    problem: str | None = None
    for attempt in range(1, MAX_EDIT_ROUNDS + 1):
        answer = interrupt(
            {
                "type": "plan",
                "attempt": attempt,
                "plan": plan.model_dump(),
                "problem": problem,
                "editable": list(EDITABLE),
            }
        )
        decision, edit = read_decision(answer)
        if decision in {"approve", "approved", "yes", "ok"}:
            return {"search_plan": plan, "plan_approved": True}
        if decision in {"cancel", "stop", "no"}:
            return {
                "plan_approved": False,
                "stop_reason": "You stopped the run at the search plan, so nothing was searched.",
            }
        if decision != "edit":
            problem = "Choose approve, edit or cancel."
            continue
        try:
            plan = apply_edit(plan, edit)
        except ValueError as exc:
            problem = str(exc)
            continue
        return {
            "search_plan": plan,
            "plan_approved": True,
            "assumptions": [f"You edited the search plan: {plan.describe()}."],
        }
    return {
        "search_plan": plan,
        "plan_approved": True,
        "run_notes": [
            "The plan edits could not be used after a few tries, so the run used the plan "
            "as shown last."
        ],
    }
