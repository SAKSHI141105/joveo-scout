from langgraph.checkpoint.memory import InMemorySaver

from scout.cli import ask_questions, drive, summarise
from scout.graph.builder import build_graph, make_serde
from tests.fakes.context import ScriptedModels, context_with, plan_for

ENG_TX = {"role": "Engineer", "location": "Texas", "country_code": "us"}
SWE = {"role": "Software Engineer", "location": "Austin, Texas", "country_code": "us"}


def test_number_picks_option_and_text_is_kept() -> None:
    payload = {
        "round": 1,
        "questions": [
            {"id": "r1q1", "text": "Which kind?", "options": ["Software", "Civil"]},
            {"id": "r1q2", "text": "Where?", "options": []},
        ],
    }
    replies = iter(["1", "Austin"])
    answers = ask_questions(payload, ask=lambda _: next(replies))
    assert answers == {"r1q1": "Software", "r1q2": "Austin"}


async def test_drive_answers_the_pause_and_finishes() -> None:
    q = [{"id": "a", "text": "Which kind of engineer?", "options": ["Software", "Civil"]}]
    models = ScriptedModels(
        {
            "intake": [ENG_TX],
            "clarity": [
                {"clear": False, "questions": q, "refined": ENG_TX},
                {"clear": True, "refined": SWE},
            ],
            "plan": [plan_for(SWE)],
        }
    )
    graph = build_graph(checkpointer=InMemorySaver(serde=make_serde()))
    shown: list[str] = []
    values = await drive(
        graph,
        {"raw_request": "Engineer, Texas"},
        {"configurable": {"thread_id": "c"}},
        context_with(models),
        ask=lambda _: "1",
        show=shown.append,
    )
    assert values["clarification_answers"][0].answer == "Software"
    assert "  done: ask_user" in shown
    assert "Software Engineer" in summarise(values)


def test_summary_shows_stop_reason() -> None:
    assert "Stopped: nope" in summarise({"stop_reason": "nope"})
