"""The plan, the tool-calling fetch loop and its guards, through the real graph."""

import json
from typing import Any

from langchain_core.messages import AIMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver

from scout.domain.models import JobPage, Posting
from scout.graph.builder import build_graph, make_serde
from scout.ports.jobs import JobsProviderError
from tests.fakes.context import ScriptedJobs, ScriptedModels, context_with

DA = {"role": "Data Analyst", "location": "Bangalore", "country_code": "in"}
PLAN = {
    "title_variants": ["Data Analyst", "BI Analyst"],
    "location": "Bangalore",
    "country_code": "in",
}


def postings(prefix: str, n: int) -> list[Posting]:
    return [Posting(id=f"adzuna:{prefix}{i}", title=f"{prefix} analyst {i}") for i in range(n)]


def call(what: str, page: int = 1, cid: str | None = None) -> dict[str, Any]:
    return {"name": "search_jobs", "args": {"what": what, "where": "", "page": page},
            "id": cid or f"{what}-{page}", "type": "tool_call"}  # fmt: skip


def models(*turns: Any, plan: Any = PLAN) -> ScriptedModels:
    return ScriptedModels(
        {"intake": [DA], "clarity": [{"clear": True, "refined": DA}], "plan": [plan]},
        tool_turns=list(turns),
    )


async def run(m: ScriptedModels, jobs: ScriptedJobs, **settings: Any) -> dict[str, Any]:
    graph = build_graph(checkpointer=InMemorySaver(serde=make_serde()))
    return await graph.ainvoke(
        {"raw_request": "Data Analyst, Bangalore"},
        {"configurable": {"thread_id": "f"}},
        context=context_with(m, jobs=jobs, **settings),
    )


async def test_model_chooses_calls_and_postings_accumulate() -> None:
    jobs = ScriptedJobs(
        {
            ("Data Analyst", 1): JobPage(postings=postings("a", 50), total_available=120),
            ("BI Analyst", 1): JobPage(postings=postings("b", 20), total_available=20),
            ("Data Analyst", 2): JobPage(postings=postings("a", 30), total_available=120),
        }
    )
    m = models(
        AIMessage(content="", tool_calls=[call("Data Analyst"), call("BI Analyst")]),
        AIMessage(content="", tool_calls=[call("Data Analyst", 2)]),
        AIMessage(content="Enough postings."),
    )
    out = await run(m, jobs)

    assert out["search_plan"].title_variants == ["Data Analyst", "BI Analyst"]
    assert out["fetch_calls"] == 3
    assert len(out["postings"]) == 100  # 50 + 20 + 30 duplicates kept raw for evidence
    assert out["volume_by_query"] == {
        "data analyst | bangalore | 30d": 120,
        "bi analyst | bangalore | 30d": 20,
    }
    assert [q.where for q in jobs.queries] == ["Bangalore"] * 3  # empty where uses the plan
    assert all(q.country == "in" for q in jobs.queries)

    # The model only ever saw short summaries, never the postings themselves.
    tool_results = [msg for msg in out["messages"] if isinstance(msg, ToolMessage)]
    second = json.loads(tool_results[2].content)
    assert second == {
        "returned": 30, "new_unique": 0, "total_available": 120,
        "sample_titles": [f"a analyst {i}" for i in range(5)],
        "searches_left": 12,
    }  # fmt: skip
    assert all(len(msg.content) < 600 for msg in tool_results)


async def test_loop_stops_at_the_run_budget() -> None:
    jobs = ScriptedJobs()
    greedy = [
        AIMessage(content="", tool_calls=[call("x", p, f"c{t}{p}") for p in range(1, 4)])
        for t in range(3)
    ]
    out = await run(models(*greedy), jobs, adzuna_max_calls_per_run=4)

    assert out["fetch_calls"] == 4
    assert len(jobs.queries) == 4
    assert any("Trimmed" in n for n in out["run_notes"])
    assert out["run_notes"][-1] == "Stopped searching: search budget used up."
    # Every tool call has an answer, so the history stays valid for the model.
    asked = {
        c["id"] for msg in out["messages"] if isinstance(msg, AIMessage) for c in msg.tool_calls
    }
    answered = {msg.tool_call_id for msg in out["messages"] if isinstance(msg, ToolMessage)}
    assert asked == answered


async def test_tool_error_mid_loop_is_reported_and_loop_continues() -> None:
    jobs = ScriptedJobs(
        {
            ("Data Analyst", 1): JobPage(postings=postings("a", 10), total_available=10),
            ("BI Analyst", 1): JobsProviderError("rate_limited", "HTTP 429", attempts=3),
        }
    )
    m = models(
        AIMessage(content="", tool_calls=[call("Data Analyst"), call("BI Analyst")]),
        AIMessage(content="Stopping after the rate limit."),
    )
    out = await run(m, jobs)
    assert len(out["postings"]) == 10
    assert "rate limit" in out["fetch_errors"][0]
    assert out["fetch_calls"] == 2
    error_msg = [msg for msg in out["messages"] if isinstance(msg, ToolMessage)][1]
    assert "error" in json.loads(error_msg.content)


async def test_model_that_never_searches_gets_the_plan_searched() -> None:
    jobs = ScriptedJobs(
        {("Data Analyst", 1): JobPage(postings=postings("a", 5), total_available=5)}
    )
    m = models(AIMessage(content="I don't need to search."), AIMessage(content="Done."))
    out = await run(m, jobs)
    assert [q.what for q in jobs.queries] == ["Data Analyst", "BI Analyst"]
    assert len(out["postings"]) == 5


async def test_plan_falls_back_and_role_is_always_first() -> None:
    from scout.ports.llm import StructuredOutputError

    jobs = ScriptedJobs()
    m = models(AIMessage(content="Done."), plan=StructuredOutputError("down"))
    m.tool_turns.insert(0, AIMessage(content="", tool_calls=[call("Data Analyst")]))
    out = await run(m, jobs)
    assert out["search_plan"].title_variants == ["Data Analyst"]
    assert "only the role title" in out["run_notes"][0]
