from langchain_core.messages import AIMessage, HumanMessage
from langgraph.types import Send

from scout.domain.models import ParsedRequest, Posting
from scout.graph import routing
from scout.graph.state import ScoutState


def posting(i: int) -> Posting:
    return Posting(id=f"adzuna:{i}", title="Data Analyst")


def test_clarity_routes() -> None:
    assert routing.route_after_clarity({"request_clear": True}) == "plan_search"
    assert routing.route_after_clarity({"request_clear": False}) == "ask_user"
    assert routing.route_after_clarity({}) == "ask_user"
    stopped: ScoutState = {"request_clear": True, "stop_reason": "unsupported country"}
    assert routing.route_after_clarity(stopped) == "finalize"


def test_plan_and_approval_routes() -> None:
    assert routing.route_after_plan({"plan_approved": True}) == "fetch_agent"
    assert routing.route_after_plan({"plan_approved": False}) == "approve_plan"
    assert routing.route_after_approval({}) == "fetch_agent"
    assert routing.route_after_approval({"stop_reason": "cancelled"}) == "finalize"


def test_fetch_route_follows_tool_calls() -> None:
    call = AIMessage(content="", tool_calls=[{"name": "search_jobs", "args": {}, "id": "1"}])
    assert routing.route_after_fetch({"messages": [call]}) == "tools"
    assert routing.route_after_fetch({"messages": [AIMessage(content="done")]}) == (
        "dedupe_and_filter"
    )
    assert routing.route_after_fetch({"messages": [HumanMessage(content="hi")]}) == (
        "dedupe_and_filter"
    )
    assert routing.route_after_fetch({}) == "dedupe_and_filter"


def test_sufficiency_broaden_and_empty() -> None:
    assert routing.route_after_sufficiency({"sufficiency": "broaden"}) == "broaden_search"
    assert routing.route_after_sufficiency({"sufficiency": "empty"}) == "merge_analysis"
    assert routing.route_after_sufficiency({"sufficiency": "enough", "analysis_queue": []}) == (
        "merge_analysis"
    )


def test_sufficiency_fans_out_one_send_per_batch() -> None:
    state: ScoutState = {
        "sufficiency": "enough",
        "analysis_queue": [posting(i) for i in range(450)],
        "batch_size": 80,
        "parsed_request": ParsedRequest(role="Data Analyst", location="Bangalore"),
    }
    sends = routing.route_after_sufficiency(state)
    assert isinstance(sends, list)
    assert all(isinstance(s, Send) and s.node == "analyse_batch" for s in sends)
    assert [len(s.arg["postings"]) for s in sends] == [80, 80, 80, 80, 80, 50]
    assert {s.arg["total_batches"] for s in sends} == {6}
    assert [s.arg["batch_id"] for s in sends] == list(range(6))
    assert sends[0].arg["role"] == "Data Analyst"


def test_validate_route() -> None:
    assert routing.route_after_validate({"brief_valid": True}) == "finalize"
    assert routing.route_after_validate({"brief_valid": False}) == "write_brief"
