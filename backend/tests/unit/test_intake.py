"""Intake and clarity nodes, with hand-written model answers (no network)."""

from typing import Any

from langgraph.runtime import Runtime

from scout.domain.models import ParsedRequest, QAPair
from scout.graph.deps import ScoutContext
from scout.graph.nodes.intake import EMPTY_REQUEST, clarity_check, intake_parse
from scout.graph.state import ScoutState
from scout.ports.llm import StructuredOutputError
from tests.fakes.context import ScriptedModels, context_with


def rt(models: ScriptedModels, **settings: Any) -> Runtime[ScoutContext]:
    return Runtime(context=context_with(models, **settings))


DA_BLR = {"role": "Data Analyst", "location": "Bangalore", "country_code": "IN"}
ENG_TX = {"role": "Engineer", "location": "Texas", "country_code": "us"}
ENG_TX_QUESTIONS = [
    {"id": "a", "text": "Which kind of engineer?", "options": ["Software", "Civil"]},
    {"id": "b", "text": "All of Texas, or one city?", "options": ["Whole state", "Austin"]},
]


async def test_intake_parses_and_fills_currency() -> None:
    models = ScriptedModels({"intake": [DA_BLR]})
    out = await intake_parse({"raw_request": "Data Analyst, Bangalore"}, runtime=rt(models))
    parsed = out["parsed_request"]
    assert (parsed.role, parsed.country_code, parsed.currency) == ("Data Analyst", "in", "INR")
    assert "<request>Data Analyst, Bangalore</request>" in models.calls[0][1][1].content


async def test_intake_empty_request_stops_without_a_model_call() -> None:
    models = ScriptedModels({})
    out = await intake_parse({"raw_request": "   "}, runtime=rt(models))
    assert out == {"stop_reason": EMPTY_REQUEST}
    assert models.calls == []


async def test_intake_falls_back_to_comma_split() -> None:
    models = ScriptedModels({"intake": [StructuredOutputError("down")]})
    out = await intake_parse({"raw_request": "Nurse, London"}, runtime=rt(models))
    assert out["parsed_request"].role == "Nurse"
    assert out["parsed_request"].location == "London"
    assert "split into role and location" in out["assumptions"][0]


def state_for(parsed: dict[str, Any], **extra: Any) -> ScoutState:
    state: ScoutState = {"raw_request": "x", "parsed_request": ParsedRequest(**parsed)}
    state.update(extra)  # type: ignore[typeddict-item]
    return state


async def test_clear_request_goes_straight_through() -> None:
    verdict = {"clear": True, "refined": DA_BLR}
    out = await clarity_check(state_for(DA_BLR), runtime=rt(ScriptedModels({"clarity": [verdict]})))
    assert out["request_clear"] is True
    assert out["clarification_questions"] == []
    assert out["parsed_request"].country_code == "in"


async def test_engineer_texas_is_unclear_with_two_questions() -> None:
    verdict = {
        "clear": False,
        "ambiguities": ["Engineer covers many fields", "Texas is a whole state"],
        "questions": ENG_TX_QUESTIONS,
        "refined": ENG_TX,
    }
    out = await clarity_check(state_for(ENG_TX), runtime=rt(ScriptedModels({"clarity": [verdict]})))
    assert out["request_clear"] is False
    assert [q.id for q in out["clarification_questions"]] == ["r1q1", "r1q2"]
    assert len(out["ambiguities"]) == 2


async def test_questions_are_capped_at_three() -> None:
    many = [{"id": str(i), "text": f"q{i}?"} for i in range(5)]
    verdict = {"clear": False, "questions": many, "refined": ENG_TX}
    out = await clarity_check(state_for(ENG_TX), runtime=rt(ScriptedModels({"clarity": [verdict]})))
    assert len(out["clarification_questions"]) == 3


async def test_answers_refine_the_request() -> None:
    refined = {"role": "Software Engineer", "location": "Austin, Texas", "country_code": "us"}
    answers = [QAPair(question="Which kind of engineer?", answer="Software")]
    models = ScriptedModels({"clarity": [{"clear": True, "refined": refined}]})
    state = state_for(ENG_TX, clarification_answers=answers, clarify_rounds=1)
    out = await clarity_check(state, runtime=rt(models))
    assert out["parsed_request"].role == "Software Engineer"
    assert out["request_clear"] is True
    assert '"answer": "Software"' in models.calls[0][1][1].content


async def test_still_vague_after_max_rounds_proceeds_with_assumption() -> None:
    verdict = {
        "clear": False,
        "questions": ENG_TX_QUESTIONS[:1],
        "refined": ENG_TX,
        "assumptions": ["Read 'Engineer' as Software Engineer, the largest market."],
    }
    state = state_for(ENG_TX, clarify_rounds=2)
    out = await clarity_check(state, runtime=rt(ScriptedModels({"clarity": [verdict]})))
    assert out["request_clear"] is True
    assert "Software Engineer" in out["assumptions"][0]
    assert "after 2 rounds" in out["run_notes"][-1]


async def test_unknown_location_asks_once_then_stops() -> None:
    atlantis = {"role": "Barista", "location": "Atlantis", "country_code": None}
    verdict = {"clear": True, "refined": atlantis}
    first = await clarity_check(
        state_for(atlantis), runtime=rt(ScriptedModels({"clarity": [verdict]}))
    )
    assert first["request_clear"] is False
    assert "Atlantis" in first["clarification_questions"][0].text

    second = await clarity_check(
        state_for(atlantis, clarify_rounds=1), runtime=rt(ScriptedModels({"clarity": [verdict]}))
    )
    assert "couldn't find job postings data for 'Atlantis'" in second["stop_reason"]


async def test_model_failure_falls_back_to_simple_rule() -> None:
    models = ScriptedModels({"clarity": [StructuredOutputError("down")]})
    out = await clarity_check(state_for(DA_BLR), runtime=rt(models))
    assert out["request_clear"] is True
    assert "skipped" in out["assumptions"][0]

    models = ScriptedModels({"clarity": [StructuredOutputError("down")]})
    role_only = {"role": "Data Analyst", "location": "", "country_code": "in"}
    out = await clarity_check(state_for(role_only), runtime=rt(models))
    assert out["request_clear"] is False
    assert out["clarification_questions"][0].id == "r1q1"


async def test_stop_reason_is_passed_through() -> None:
    models = ScriptedModels({})
    out = await clarity_check({"stop_reason": EMPTY_REQUEST}, runtime=rt(models))
    assert out == {}


async def test_fallback_split_resolves_indian_city() -> None:
    models = ScriptedModels({"intake": [StructuredOutputError("down")]})
    out = await intake_parse({"raw_request": "Data Analyst, Bangalore"}, runtime=rt(models))
    parsed = out["parsed_request"]
    assert (parsed.location, parsed.country_code, parsed.currency) == ("Bangalore", "in", "INR")


async def test_fallback_split_without_comma() -> None:
    models = ScriptedModels({"intake": [StructuredOutputError("down")]})
    out = await intake_parse({"raw_request": "Data Analyst in Pune"}, runtime=rt(models))
    parsed = out["parsed_request"]
    assert (parsed.role, parsed.location, parsed.country_code) == ("Data Analyst", "Pune", "in")


async def test_chosen_location_option_resolves_when_model_is_down() -> None:
    state = state_for(
        {"role": "Data Analyst", "location": "Atlantis"},
        clarify_rounds=1,
        clarification_answers=[
            QAPair(question="Which supported location should I use?", answer="Bangalore, India")
        ],
    )
    models = ScriptedModels({"clarity": [StructuredOutputError("down")]})
    out = await clarity_check(state, runtime=rt(models))
    assert "stop_reason" not in out
    assert out["request_clear"] is True
    assert (out["parsed_request"].location, out["parsed_request"].country_code) == (
        "Bangalore",
        "in",
    )
