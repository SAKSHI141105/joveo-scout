"""Understand the request: parse it, then judge whether it is clear enough to search."""

from __future__ import annotations

import json

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langgraph.runtime import Runtime
from pydantic import BaseModel, Field

from scout.domain.models import ADZUNA_COUNTRIES, ClarifyingQuestion, ParsedRequest
from scout.domain.places import resolve_location
from scout.graph.deps import ScoutContext
from scout.graph.memory import clean_currency, load_prefs
from scout.graph.nodes import Update
from scout.graph.prompts import load
from scout.graph.state import ScoutState
from scout.logging import get_logger
from scout.ports.llm import StructuredOutputError

log = get_logger(__name__)

EMPTY_REQUEST = (
    "The request was empty. Name a role and a location, for example 'Data Analyst, Bangalore'."
)
MAX_QUESTIONS = 3


class ClarityVerdict(BaseModel):
    clear: bool
    ambiguities: list[str] = Field(default_factory=list)
    questions: list[ClarifyingQuestion] = Field(default_factory=list)
    refined: ParsedRequest
    assumptions: list[str] = Field(default_factory=list)


def normalise(parsed: ParsedRequest) -> ParsedRequest:
    """Tidy fields and fill the currency from the country when the user named none."""
    code = (parsed.country_code or "").strip().lower() or None
    location = parsed.location.strip()
    if code not in ADZUNA_COUNTRIES and (found := resolve_location(location)):
        location, code = found
    currency = (parsed.currency or "").strip().upper() or None
    if currency is None and code in ADZUNA_COUNTRIES:
        currency = ADZUNA_COUNTRIES[code]
    return parsed.model_copy(
        update={
            "role": parsed.role.strip(),
            "location": location,
            "country_code": code,
            "currency": currency,
        }
    )


def split_fallback(raw: str) -> ParsedRequest:
    """Used only when every model failed: 'role, location' split on the first comma.

    Without a comma, 'Data Analyst in Pune' is split on the last ' in '.
    """
    role, comma, location = raw.partition(",")
    if not comma:
        head, sep, tail = raw.rpartition(" in ")
        if sep and head.strip() and tail.strip():
            role, location = head, tail
    return ParsedRequest(role=role.strip(), location=location.strip())


async def currency_choice(
    named: str | None, state: ScoutState, runtime: Runtime[ScoutContext]
) -> Update:
    """A currency named in the request wins; otherwise one remembered for this user."""
    if code := clean_currency(named):
        return {"display_currency": code, "currency_source": "request"}
    if named:
        return {
            "assumptions": [
                f"Salaries cannot be shown in {named.upper()}, so they stay in the local currency."
            ]
        }
    prefs = await load_prefs(runtime.store, state.get("user_id"))
    if code := clean_currency(prefs.get("currency")):
        return {
            "display_currency": code,
            "currency_source": "memory",
            "assumptions": [f"Salaries are shown in {code}, the currency you chose before."],
        }
    return {}


async def intake_parse(state: ScoutState, *, runtime: Runtime[ScoutContext]) -> Update:
    raw = (state.get("raw_request") or "").strip()
    if not raw:
        return {"stop_reason": EMPTY_REQUEST}
    messages: list[BaseMessage] = [
        SystemMessage(content=load("intake")),
        HumanMessage(content=f"<request>{raw}</request>"),
    ]
    try:
        result = await runtime.context.models.structured(ParsedRequest, messages, task="intake")
    except StructuredOutputError as exc:
        log.warning("intake fell back to a comma split: %s", exc)
        update: Update = {
            "parsed_request": normalise(split_fallback(raw)),
            "assumptions": [
                "The language model was unavailable, so the request was split into role and "
                "location by its comma."
            ],
        }
        named = None
    else:
        update = {"parsed_request": normalise(result.value), "run_notes": result.notes}
        named = result.value.currency
    choice = await currency_choice(named, state, runtime)
    update["assumptions"] = [*update.get("assumptions", []), *choice.pop("assumptions", [])]
    return update | choice


def _clarity_messages(state: ScoutState, parsed: ParsedRequest) -> list[BaseMessage]:
    payload = {
        "original_request": state.get("raw_request", ""),
        "parsed_request": parsed.model_dump(),
        "answers_so_far": [qa.model_dump() for qa in state.get("clarification_answers") or []],
    }
    return [
        SystemMessage(content=load("clarity")),
        HumanMessage(content=f"<input>{json.dumps(payload, ensure_ascii=False)}</input>"),
    ]


def _location_question(location: str, round_no: int) -> ClarifyingQuestion:
    return ClarifyingQuestion(
        id=f"r{round_no}q1",
        text=(
            f"I can't search job postings for '{location or 'that location'}'. "
            "Which supported location should I use?"
        ),
        options=["Bangalore, India", "London, UK", "New York, US", "Sydney, Australia"],
    )


def _unsupported_stop(location: str) -> str:
    countries = ", ".join(sorted(ADZUNA_COUNTRIES))
    return (
        f"I couldn't find job postings data for '{location or 'that location'}'. The jobs "
        f"source covers these country codes: {countries}. Try again with a city or country "
        "in one of them."
    )


async def clarity_check(state: ScoutState, *, runtime: Runtime[ScoutContext]) -> Update:
    if state.get("stop_reason"):
        return {}
    settings = runtime.context.settings
    parsed = state["parsed_request"]
    rounds = state.get("clarify_rounds", 0)
    out_of_rounds = rounds >= settings.max_clarify_rounds
    update: Update = {}

    try:
        result = await runtime.context.models.structured(
            ClarityVerdict, _clarity_messages(state, parsed), task="clarity"
        )
        verdict = result.value
        update["run_notes"] = result.notes
    except StructuredOutputError as exc:
        log.warning("clarity check fell back to a simple rule: %s", exc)
        missing = not parsed.role or not parsed.location
        verdict = ClarityVerdict(
            clear=not missing,
            ambiguities=["The role or the location is missing."] if missing else [],
            questions=[
                ClarifyingQuestion(
                    id="q1",
                    text="Which role, and where? For example 'Data Analyst, Bangalore'.",
                )
            ]
            if missing
            else [],
            refined=parsed,
            assumptions=[]
            if missing
            else ["The clarity check was skipped because the language model was unavailable."],
        )

    refined = normalise(verdict.refined)
    if not refined.role:
        refined = refined.model_copy(update={"role": parsed.role})
    if not refined.location:
        refined = refined.model_copy(update={"location": parsed.location})
    update["parsed_request"] = refined

    # An answer to "which location?" settles it even when the model could not read it.
    if not refined.is_supported_country:
        for qa in reversed(state.get("clarification_answers") or []):
            if found := resolve_location(qa.answer):
                location, code = found
                refined = normalise(
                    refined.model_copy(update={"location": location, "country_code": code})
                )
                update["parsed_request"] = refined
                break

    # Location the jobs source cannot search: ask once, then stop with a clear message.
    if not refined.is_supported_country:
        if rounds >= 1 or out_of_rounds:
            update["stop_reason"] = _unsupported_stop(refined.location)
            return update
        update.update(
            request_clear=False,
            ambiguities=[f"'{refined.location}' is not a location the jobs source covers."],
            clarification_questions=[_location_question(refined.location, rounds + 1)],
        )
        return update

    if verdict.clear or out_of_rounds:
        update.update(request_clear=True, ambiguities=[], clarification_questions=[])
        if verdict.assumptions:
            update["assumptions"] = verdict.assumptions
        if not verdict.clear:
            update["run_notes"] = [
                *update.get("run_notes", []),
                f"Still unclear after {rounds} rounds of questions, so I went ahead with the "
                "assumptions listed.",
            ]
        return update

    questions = [
        q.model_copy(update={"id": f"r{rounds + 1}q{i + 1}"})
        for i, q in enumerate(verdict.questions[:MAX_QUESTIONS])
    ]
    if not questions:  # the model said unclear but asked nothing: proceed on its reading
        update.update(request_clear=True, ambiguities=[], clarification_questions=[])
        update["assumptions"] = verdict.assumptions or verdict.ambiguities
        return update
    update.update(
        request_clear=False, ambiguities=verdict.ambiguities, clarification_questions=questions
    )
    return update
