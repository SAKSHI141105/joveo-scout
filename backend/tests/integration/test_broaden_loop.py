"""Broaden loop and the honest-continue path, through the real graph."""

from typing import Any

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.memory import InMemorySaver

from scout.domain.models import JobPage, Posting
from scout.graph.builder import build_graph, make_serde
from scout.ports.llm import StructuredOutputError
from tests.fakes.context import ScriptedJobs, ScriptedModels, context_with

GB = {"role": "Glassblower", "location": "Shimla", "country_code": "in"}
PLAN = {"title_variants": ["Glassblower"], "location": "Shimla", "country_code": "in"}


STEP_1 = {"title_variants": ["Glass Artist"], "location": "Shimla", "reason": "Added a title."}
STEP_2 = {"title_variants": ["Glassblower"], "location": "Himachal Pradesh", "reason": "Wider."}


def call(what: str, where: str = "") -> dict[str, Any]:
    return {"name": "search_jobs", "args": {"what": what, "where": where}, "id": f"{what}-{where}"}


def few(prefix: str, n: int) -> list[Posting]:
    return [Posting(id=f"adzuna:{prefix}{i}", title="Glassblower") for i in range(n)]


async def run(models: ScriptedModels, jobs: ScriptedJobs) -> dict[str, Any]:
    graph = build_graph(checkpointer=InMemorySaver(serde=make_serde()))
    return await graph.ainvoke(
        {"raw_request": "Glassblower, Shimla"},
        {"configurable": {"thread_id": "b"}},
        context=context_with(models, jobs=jobs, max_broaden_retries=2),
    )


async def test_three_postings_continues_after_two_retries() -> None:
    jobs = ScriptedJobs({("Glassblower", 1): JobPage(postings=few("a", 3), total_available=3)})
    models = ScriptedModels(
        {
            "intake": [GB],
            "clarity": [{"clear": True, "refined": GB}],
            "plan": [PLAN],
            "broaden": [
                {
                    "title_variants": ["Glass Artist"],
                    "location": "Shimla",
                    "reason": "Added a close title.",
                },
                {
                    "title_variants": ["Glassblower"],
                    "location": "Himachal Pradesh",
                    "reason": "Widened to the state.",
                },
            ],
        },
        tool_turns=[
            AIMessage(content="", tool_calls=[call("Glassblower")]),
            AIMessage(content="Done."),
            AIMessage(content="", tool_calls=[call("Glass Artist")]),
            AIMessage(content="Done."),
            AIMessage(content="", tool_calls=[call("Glassblower", "Himachal Pradesh")]),
            AIMessage(content="Done."),
        ],
    )
    out = await run(models, jobs)

    assert out["retry_count"] == 2
    assert len(out["broaden_history"]) == 2
    assert out["search_plan"].title_variants == ["Glassblower", "Glass Artist"]
    assert out["search_plan"].location == "Himachal Pradesh"
    assert out["search_plan"].max_days_old == 120
    assert len(out["deduped_postings"]) == 3  # the same 3 ads came back each time
    assert out["sufficiency"] == "enough"
    assert any("Only 3 postings" in n and "after 2 broader searches" in n for n in out["run_notes"])
    assert "Himachal Pradesh" in out["assumptions"][0]
    # Each broaden told the model about the new plan, which also resets the round cap.
    plans = [m for m in out["messages"] if isinstance(m, HumanMessage)]
    assert len(plans) == 3 and "widened" in str(plans[1].content)


async def test_zero_postings_with_broaden_failing_ends_empty() -> None:
    models = ScriptedModels(
        {
            "intake": [GB],
            "clarity": [{"clear": True, "refined": GB}],
            "plan": [PLAN],
            "broaden": [StructuredOutputError("down"), StructuredOutputError("down")],
        }
    )
    out = await run(models, ScriptedJobs())
    assert out["retry_count"] == 2
    assert out["search_plan"].location == ""  # fallback step 2: whole country
    assert out["sufficiency"] == "empty"
    assert out["analysis_queue"] == []
    assert any("whole country" in h for h in out["broaden_history"])
