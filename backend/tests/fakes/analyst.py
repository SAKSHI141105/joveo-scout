"""Shared fakes for graph runs that start right after dedupe.

The model answers analysis calls from a fixed table keyed by posting id, so the same posting
always gets the same extraction no matter which batch it lands in. Hand-written, not recorded.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.memory import InMemorySaver

from scout.domain.analysis import PostingExtraction
from scout.domain.models import ParsedRequest, Posting, SearchPlan
from scout.graph.builder import build_graph, make_serde
from scout.ports.llm import StructuredOutputError, StructuredResult
from tests.fakes.context import context_with

ID_RE = re.compile(r'<posting id="([^"]+)">')
SKILL_SETS = [
    ["SQL", "Excel"],
    ["sql", "Power BI", "Looker Studio"],
    ["Python", "Google Data Studio"],
]


def make_postings(n: int) -> list[Posting]:
    out = []
    for i in range(n):
        title = "Data Entry Operator" if i % 10 == 9 else "Data Analyst"
        out.append(
            Posting(
                id=f"adzuna:{i}",
                title=title,
                company=f"Company {i % 12}",
                snippet=f"We need {', '.join(SKILL_SETS[i % 3])}.",
                salary_min=600_000 + 1_000 * i,
                salary_max=800_000 + 1_000 * i,
            )
        )
    return out


def extraction(p: Posting) -> PostingExtraction:
    i = int(p.id.split(":")[1])
    relevant = p.title == "Data Analyst"
    return PostingExtraction(
        posting_id=p.id,
        relevant=relevant,
        skills=SKILL_SETS[i % 3] if relevant else ["Typing"],
        seniority="senior" if i % 4 == 0 else None,
        work_mode="hybrid" if i % 5 == 0 else None,
    )


class AnalystModels:
    def __init__(
        self,
        postings: list[Posting],
        *,
        fail_ids: frozenset[str] = frozenset(),
        fail_over: int | None = None,
        fail_all: bool = False,
        groups: list[dict[str, Any]] | None = None,
        briefs: list[Any] | None = None,
    ) -> None:
        self.table = {p.id: extraction(p) for p in postings}
        self.fail_ids, self.fail_over, self.fail_all = fail_ids, fail_over, fail_all
        self.groups = groups or []
        self.briefs = list(briefs or [])
        self.brief_inputs: list[str] = []
        self.batch_sizes: list[int] = []
        self.merge_inputs: list[str] = []

    async def structured(self, schema: Any, messages: Sequence[Any], *, task: str) -> Any:
        content = str(messages[-1].content)
        if task == "analyse":
            ids = ID_RE.findall(content)
            self.batch_sizes.append(len(ids))
            if self.fail_all or (self.fail_over and len(ids) > self.fail_over):
                raise StructuredOutputError("too long")
            if self.fail_ids & set(ids):
                raise StructuredOutputError("bad batch")
            value = schema.model_validate({"items": [self.table[i] for i in ids]})
        elif task == "merge_skills":
            self.merge_inputs.append(content)
            value = schema.model_validate({"groups": self.groups})
        elif task == "brief" and self.briefs:
            self.brief_inputs.append(content)
            step = self.briefs.pop(0)
            if isinstance(step, Exception):
                raise step
            value = schema.model_validate(step)
        else:
            raise StructuredOutputError(f"{task} not scripted")
        return StructuredResult(value=value, model="fake", attempts=1)

    def with_tools(self, tools: Sequence[Any]) -> Any:
        raise AssertionError("no tool calls after fetching")


def seed(postings: list[Posting]) -> dict[str, Any]:
    parsed = ParsedRequest(role="Data Analyst", location="Bangalore", country_code="in")
    return {
        "raw_request": "Data Analyst, Bangalore",
        "parsed_request": parsed,
        "search_plan": SearchPlan(
            title_variants=["Data Analyst"], location="Bangalore", country_code="in"
        ),
        "deduped_postings": postings,
        "prefilter_relevant_ids": [p.id for p in postings if p.title == "Data Analyst"],
        "volume_by_query": {"data analyst": 1834},
        "fetch_calls": 5,
    }


async def run_from_dedupe(
    models: Any, postings: list[Posting], fx: Any = None, **extra_state: Any
) -> dict[str, Any]:
    """Start the real graph right after dedupe, so it runs sufficiency, Send, merge, stats."""
    graph = build_graph(checkpointer=InMemorySaver(serde=make_serde()))
    config: RunnableConfig = {"configurable": {"thread_id": "a"}, "max_concurrency": 4}
    ctx = context_with(models)
    ctx.fx = fx
    await graph.aupdate_state(config, seed(postings) | extra_state, as_node="dedupe_and_filter")
    async for _ in graph.astream(None, config, context=ctx, stream_mode="updates"):
        pass
    snapshot = await graph.aget_state(config)
    return dict(snapshot.values)
