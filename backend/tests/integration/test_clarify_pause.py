"""Pause and resume through the real graph with an in-memory and a SQLite checkpointer."""

from pathlib import Path
from typing import Any

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from scout.graph.builder import build_graph, make_serde, open_checkpointer
from scout.graph.nodes.clarify import NO_ANSWER
from tests.fakes.context import ScriptedModels, context_with, fake_settings, plan_for

ENG_TX = {"role": "Engineer", "location": "Texas", "country_code": "us"}
SWE_AUSTIN = {"role": "Software Engineer", "location": "Austin, Texas", "country_code": "us"}
QUESTIONS = [
    {"id": "a", "text": "Which kind of engineer?", "options": ["Software", "Civil"]},
    {"id": "b", "text": "All of Texas, or one city?", "options": ["Whole state", "Austin"]},
]
UNCLEAR = {"clear": False, "questions": QUESTIONS, "refined": ENG_TX}


def cfg(thread: str) -> dict[str, Any]:
    return {"configurable": {"thread_id": thread}}


async def test_engineer_texas_pauses_and_resumes() -> None:
    models = ScriptedModels(
        {
            "intake": [ENG_TX],
            "clarity": [UNCLEAR, {"clear": True, "refined": SWE_AUSTIN}],
            "plan": [plan_for(SWE_AUSTIN)],
        }
    )
    ctx = context_with(models)
    graph = build_graph(checkpointer=InMemorySaver(serde=make_serde()))

    paused = await graph.ainvoke({"raw_request": "Engineer, Texas"}, cfg("t-42"), context=ctx)
    payload = paused["__interrupt__"][0].value
    assert payload["type"] == "clarify"
    assert [q["id"] for q in payload["questions"]] == ["r1q1", "r1q2"]
    snapshot = await graph.aget_state(cfg("t-42"))
    assert snapshot.next == ("ask_user",)

    done = await graph.ainvoke(
        Command(resume={"r1q1": "Software", "r1q2": "Austin"}), cfg("t-42"), context=ctx
    )
    assert done["parsed_request"].role == "Software Engineer"
    assert [qa.answer for qa in done["clarification_answers"]] == ["Software", "Austin"]
    assert done["clarify_rounds"] == 1
    assert (await graph.aget_state(cfg("t-42"))).next == ()


async def test_resume_from_a_fresh_graph_with_sqlite(tmp_path: Path) -> None:
    settings = fake_settings(checkpointer="sqlite", sqlite_path=tmp_path / "scout.sqlite")
    models = ScriptedModels(
        {
            "intake": [ENG_TX],
            "clarity": [UNCLEAR, {"clear": True, "refined": SWE_AUSTIN}],
            "plan": [plan_for(SWE_AUSTIN)],
        }
    )
    ctx = context_with(models)
    async with open_checkpointer(settings) as saver:
        graph = build_graph(checkpointer=saver)
        paused = await graph.ainvoke({"raw_request": "Engineer, Texas"}, cfg("t-1"), context=ctx)
        assert "__interrupt__" in paused

    # A new saver and a new graph, as a new process would have.
    async with open_checkpointer(settings) as saver:
        graph = build_graph(checkpointer=saver)
        snapshot = await graph.aget_state(cfg("t-1"))
        assert snapshot.next == ("ask_user",)
        assert snapshot.values["parsed_request"].role == "Engineer"
        done = await graph.ainvoke(
            Command(resume={"r1q1": "Software", "r1q2": "Austin"}), cfg("t-1"), context=ctx
        )
    assert done["request_clear"] is True
    assert done["parsed_request"].location == "Austin, Texas"


async def test_vague_answer_two_rounds_then_assume() -> None:
    narrower = {
        "clear": False,
        "questions": [{"id": "x", "text": "Software, civil, or something else?"}],
        "refined": ENG_TX,
    }
    forced = {
        "clear": False,
        "questions": [{"id": "x", "text": "?"}],
        "refined": ENG_TX,
        "assumptions": ["Read 'Engineer' as Software Engineer, the largest market."],
    }
    models = ScriptedModels(
        {"intake": [ENG_TX], "clarity": [UNCLEAR, narrower, forced], "plan": [plan_for(ENG_TX)]}
    )
    ctx = context_with(models)
    graph = build_graph(checkpointer=InMemorySaver(serde=make_serde()))

    await graph.ainvoke({"raw_request": "Engineer, Texas"}, cfg("v"), context=ctx)
    second = await graph.ainvoke(
        Command(resume={"r1q1": "any", "r1q2": "any"}), cfg("v"), context=ctx
    )
    assert second["__interrupt__"][0].value["round"] == 2
    done = await graph.ainvoke(Command(resume="whatever"), cfg("v"), context=ctx)

    assert done["clarify_rounds"] == 2
    assert done["request_clear"] is True
    assert "Software Engineer" in done["assumptions"][0]
    assert any("after 2 rounds" in note for note in done["run_notes"])


async def test_unsupported_country_asks_once_then_ends_clearly() -> None:
    atlantis = {"role": "Barista", "location": "Atlantis", "country_code": None}
    verdict = {"clear": True, "refined": atlantis}
    models = ScriptedModels({"intake": [atlantis], "clarity": [verdict, verdict]})
    ctx = context_with(models)
    graph = build_graph(checkpointer=InMemorySaver(serde=make_serde()))

    paused = await graph.ainvoke({"raw_request": "Barista, Atlantis"}, cfg("u"), context=ctx)
    assert "Atlantis" in paused["__interrupt__"][0].value["questions"][0]["text"]
    done = await graph.ainvoke(Command(resume={"answers": {}}), cfg("u"), context=ctx)

    assert "couldn't find job postings data" in done["stop_reason"]
    assert done["clarification_answers"][0].answer == NO_ANSWER
    assert "search_plan" not in done  # never searched
