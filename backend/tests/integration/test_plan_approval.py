"""The plan approval pause through the real graph."""

from typing import Any

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from scout.cli import ask_plan, drive
from scout.graph.builder import build_graph, make_serde
from scout.graph.nodes.plan import MAX_EDIT_ROUNDS
from tests.fakes.context import ScriptedModels, context_with, plan_for

DA_BLR = {"role": "Data Analyst", "location": "Bangalore", "country_code": "in"}


def cfg(thread: str) -> dict[str, Any]:
    return {"configurable": {"thread_id": thread}}


def clear_request() -> ScriptedModels:
    return ScriptedModels(
        {
            "intake": [DA_BLR],
            "clarity": [{"clear": True, "refined": DA_BLR}],
            "plan": [plan_for(DA_BLR)],
        }
    )


async def paused_at_plan(thread: str, **overrides: Any) -> tuple[Any, Any, dict[str, Any]]:
    ctx = context_with(clear_request(), **overrides)
    graph = build_graph(checkpointer=InMemorySaver(serde=make_serde()))
    out = await graph.ainvoke(
        {"raw_request": "Data Analyst, Bangalore", "require_plan_approval": True},
        cfg(thread),
        context=ctx,
    )
    return graph, ctx, out


async def test_off_by_default_goes_straight_through() -> None:
    ctx = context_with(clear_request())
    graph = build_graph(checkpointer=InMemorySaver(serde=make_serde()))
    out = await graph.ainvoke({"raw_request": "Data Analyst, Bangalore"}, cfg("a"), context=ctx)
    assert "__interrupt__" not in out
    assert out["plan_approved"] is True


async def test_setting_turns_it_on() -> None:
    ctx = context_with(clear_request(), require_plan_approval=True)
    graph = build_graph(checkpointer=InMemorySaver(serde=make_serde()))
    out = await graph.ainvoke({"raw_request": "Data Analyst, Bangalore"}, cfg("s"), context=ctx)
    assert out["__interrupt__"][0].value["type"] == "plan"


async def test_pause_shows_the_plan_then_approve_runs_on() -> None:
    graph, ctx, out = await paused_at_plan("b")
    payload = out["__interrupt__"][0].value
    assert payload["type"] == "plan"
    assert payload["plan"]["title_variants"] == ["Data Analyst"]
    assert payload["problem"] is None
    assert (await graph.aget_state(cfg("b"))).next == ("approve_plan",)

    done = await graph.ainvoke(Command(resume={"decision": "approve"}), cfg("b"), context=ctx)
    assert done["plan_approved"] is True
    assert (await graph.aget_state(cfg("b"))).next == ()


async def test_edit_is_used_and_noted() -> None:
    graph, ctx, _ = await paused_at_plan("c")
    edit = {"decision": "edit", "plan": {"title_variants": ["BI Analyst"], "max_days_old": 30}}
    done = await graph.ainvoke(Command(resume=edit), cfg("c"), context=ctx)
    assert done["search_plan"].title_variants == ["BI Analyst"]
    assert done["search_plan"].max_days_old == 30
    assert any("edited the search plan" in a for a in done["assumptions"])


async def test_bad_edit_asks_again_with_the_reason() -> None:
    graph, ctx, _ = await paused_at_plan("d")
    bad = {"decision": "edit", "plan": {"max_days_old": 400}}
    again = await graph.ainvoke(Command(resume=bad), cfg("d"), context=ctx)
    payload = again["__interrupt__"][0].value
    assert payload["attempt"] == 2
    assert "1 to 120 days" in payload["problem"]
    assert payload["plan"]["max_days_old"] == 60

    done = await graph.ainvoke(Command(resume="approve"), cfg("d"), context=ctx)
    assert done["search_plan"].max_days_old == 60
    assert done["plan_approved"] is True


async def test_cancel_stops_before_any_search() -> None:
    graph, ctx, _ = await paused_at_plan("e")
    done = await graph.ainvoke(Command(resume={"decision": "cancel"}), cfg("e"), context=ctx)
    assert "stopped the run at the search plan" in done["stop_reason"]
    assert not done.get("searches")
    assert "search plan" in done["brief_markdown"]


async def test_too_many_bad_edits_keeps_the_plan_with_a_note() -> None:
    graph, ctx, _ = await paused_at_plan("f")
    for _ in range(MAX_EDIT_ROUNDS):
        out = await graph.ainvoke(Command(resume="maybe"), cfg("f"), context=ctx)
    assert "__interrupt__" not in out
    assert out["plan_approved"] is True
    assert any("plan edits could not be used" in n for n in out["run_notes"])


async def test_cli_edit_round_trip() -> None:
    graph, ctx, _ = await paused_at_plan("g")
    replies = iter(["e", "Data Analyst, BI Analyst", "", "45"])
    values = await drive(
        graph, None, cfg("g"), ctx, ask=lambda _p: next(replies), show=lambda _s: None
    )
    assert values["search_plan"].title_variants == ["Data Analyst", "BI Analyst"]
    assert values["search_plan"].max_days_old == 45


def test_cli_enter_approves_and_c_cancels() -> None:
    payload = {"type": "plan", "plan": {"title_variants": ["X"], "country_code": "in"}}
    assert ask_plan(payload, ask=lambda _p: "") == {"decision": "approve"}
    assert ask_plan(payload, ask=lambda _p: "c") == {"decision": "cancel"}
