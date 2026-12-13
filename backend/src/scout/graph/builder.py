"""Wire nodes and edges into the scout graph.

Flow: understand the request, ask if unclear, plan, fetch with a tool-calling loop,
clean, check there is enough data (broaden if not), analyse in parallel batches,
compute numbers in Python, write and validate the brief.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.prebuilt import ToolNode
from langgraph.store.base import BaseStore
from langgraph.store.memory import InMemoryStore
from pydantic import BaseModel

from scout.config import Settings
from scout.domain import analysis as domain_analysis
from scout.domain import brief as domain_brief
from scout.domain import models as domain_models
from scout.graph import routing
from scout.graph.deps import ScoutContext
from scout.graph.nodes.analyse import analyse_batch
from scout.graph.nodes.brief import validate_brief, write_brief
from scout.graph.nodes.broaden import broaden_search
from scout.graph.nodes.clarify import ask_user
from scout.graph.nodes.dedupe import dedupe_and_filter
from scout.graph.nodes.fetch import fetch_agent
from scout.graph.nodes.finalize import finalize
from scout.graph.nodes.intake import clarity_check, intake_parse
from scout.graph.nodes.merge import merge_analysis
from scout.graph.nodes.plan import approve_plan, plan_search
from scout.graph.nodes.stats import compute_stats
from scout.graph.nodes.sufficiency import sufficiency_check
from scout.graph.state import BatchInput, ScoutState
from scout.graph.tools import TOOLS

ScoutGraph = CompiledStateGraph[Any, Any, Any, Any]


def build_graph(
    checkpointer: BaseCheckpointSaver[Any] | None = None,
    store: BaseStore | None = None,
    interrupt_after: list[str] | None = None,
) -> ScoutGraph:
    g = StateGraph(ScoutState, context_schema=ScoutContext)

    g.add_node("intake_parse", intake_parse)
    g.add_node("clarity_check", clarity_check)
    g.add_node("ask_user", ask_user)
    g.add_node("plan_search", plan_search)
    g.add_node("approve_plan", approve_plan)
    g.add_node("fetch_agent", fetch_agent)
    g.add_node("tools", ToolNode(TOOLS))
    g.add_node("dedupe_and_filter", dedupe_and_filter)
    g.add_node("sufficiency_check", sufficiency_check)
    g.add_node("broaden_search", broaden_search)
    # Each parallel task gets a BatchInput (via Send), not the whole state. mypy cannot match
    # a TypedDict to LangGraph's TypedDict protocol here, though it works at runtime.
    g.add_node("analyse_batch", analyse_batch, input_schema=BatchInput)  # type: ignore[call-overload]
    g.add_node("merge_analysis", merge_analysis)
    g.add_node("compute_stats", compute_stats)
    g.add_node("write_brief", write_brief)
    g.add_node("validate_brief", validate_brief)
    g.add_node("finalize", finalize)

    g.add_edge(START, "intake_parse")
    g.add_edge("intake_parse", "clarity_check")
    g.add_conditional_edges(
        "clarity_check",
        routing.route_after_clarity,
        ["ask_user", "plan_search", "finalize"],
    )
    g.add_edge("ask_user", "clarity_check")
    g.add_conditional_edges(
        "plan_search", routing.route_after_plan, ["approve_plan", "fetch_agent"]
    )
    g.add_conditional_edges(
        "approve_plan", routing.route_after_approval, ["fetch_agent", "finalize"]
    )
    g.add_conditional_edges(
        "fetch_agent", routing.route_after_fetch, ["tools", "dedupe_and_filter"]
    )
    g.add_edge("tools", "fetch_agent")
    g.add_edge("dedupe_and_filter", "sufficiency_check")
    g.add_conditional_edges(
        "sufficiency_check",
        routing.route_after_sufficiency,
        ["broaden_search", "analyse_batch", "merge_analysis"],
    )
    g.add_edge("broaden_search", "fetch_agent")
    g.add_edge("analyse_batch", "merge_analysis")
    g.add_edge("merge_analysis", "compute_stats")
    g.add_edge("compute_stats", "write_brief")
    g.add_edge("write_brief", "validate_brief")
    g.add_conditional_edges(
        "validate_brief", routing.route_after_validate, ["write_brief", "finalize"]
    )
    g.add_edge("finalize", END)

    return g.compile(checkpointer=checkpointer, store=store, interrupt_after=interrupt_after)


def checkpoint_types() -> list[tuple[str, str]]:
    """Our Pydantic models that may appear in a checkpoint, for the serializer allow-list."""
    allowed = []
    for module in (domain_models, domain_analysis, domain_brief):
        for name, obj in vars(module).items():
            if (
                isinstance(obj, type)
                and issubclass(obj, BaseModel)
                and obj.__module__ == (module.__name__)
            ):
                allowed.append((module.__name__, name))
    return allowed


def make_serde() -> JsonPlusSerializer:
    """Checkpoints only load types we list, so a tampered checkpoint cannot build others."""
    return JsonPlusSerializer(allowed_msgpack_modules=checkpoint_types())


@asynccontextmanager
async def open_checkpointer(settings: Settings) -> AsyncIterator[BaseCheckpointSaver[Any]]:
    """Memory for tests, SQLite for real runs so a paused run survives a restart."""
    if settings.checkpointer == "memory":
        yield InMemorySaver(serde=make_serde())
        return
    import aiosqlite
    from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

    settings.sqlite_path.parent.mkdir(parents=True, exist_ok=True)
    async with aiosqlite.connect(str(settings.sqlite_path)) as conn:
        yield AsyncSqliteSaver(conn, serde=make_serde())


@asynccontextmanager
async def open_store(settings: Settings) -> AsyncIterator[BaseStore]:
    """Long-term memory. Its own SQLite file, so it never waits on the checkpointer's lock."""
    if settings.checkpointer == "memory":
        yield InMemoryStore()
        return
    from langgraph.store.sqlite.aio import AsyncSqliteStore

    settings.store_path.parent.mkdir(parents=True, exist_ok=True)
    async with AsyncSqliteStore.from_conn_string(str(settings.store_path)) as store:
        await store.setup()
        yield store


def mermaid() -> str:
    return build_graph().get_graph().draw_mermaid()


if __name__ == "__main__":
    # Regenerate the diagram in docs: uv run python -m scout.graph.builder
    from pathlib import Path

    out = Path(__file__).resolve().parents[4] / "docs" / "graph.mmd"
    out.write_text(mermaid(), encoding="utf-8")
    print(f"wrote {out}")
