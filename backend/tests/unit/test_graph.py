from pathlib import Path

from langgraph.checkpoint.memory import InMemorySaver

from scout.graph.builder import build_graph, mermaid
from scout.graph.state import merge_dicts
from tests.fakes.context import ScriptedModels, context_with, plan_for

DIAGRAM = Path(__file__).resolve().parents[3] / "docs" / "graph.mmd"


def test_graph_has_every_node() -> None:
    nodes = set(build_graph().get_graph().nodes)
    expected = {
        "intake_parse", "clarity_check", "ask_user", "plan_search", "approve_plan",
        "fetch_agent", "tools", "dedupe_and_filter", "sufficiency_check", "broaden_search",
        "analyse_batch", "merge_analysis", "compute_stats", "write_brief", "validate_brief",
        "finalize",
    }  # fmt: skip
    assert expected <= nodes


async def test_stub_graph_runs_to_the_end_with_a_checkpointer() -> None:
    graph = build_graph(checkpointer=InMemorySaver())
    config = {"configurable": {"thread_id": "t-1"}}
    parsed = {"role": "Data Analyst", "location": "Bangalore", "country_code": "in"}
    models = ScriptedModels(
        {
            "intake": [parsed],
            "clarity": [{"clear": True, "refined": parsed}],
            "plan": [plan_for(parsed)],
        }
    )
    out = await graph.ainvoke(
        {"raw_request": "Data Analyst, Bangalore"}, config, context=context_with(models)
    )
    assert out["request_clear"] is True
    assert out["brief_valid"] is True
    snapshot = await graph.aget_state(config)
    assert snapshot.next == ()  # finished, nothing pending


def test_volume_reducer_merges_parallel_writes() -> None:
    assert merge_dicts({"a": 1}, {"b": 2}) == {"a": 1, "b": 2}
    assert merge_dicts(None, {"b": 2}) == {"b": 2}


def test_diagram_in_docs_matches_code() -> None:
    assert DIAGRAM.read_text(encoding="utf-8") == mermaid(), (
        "docs/graph.mmd is out of date: run `uv run python -m scout.graph.builder`"
    )
