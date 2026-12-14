from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from scout.config import Settings
from scout.domain.models import JobPage, JobQuery
from scout.graph.deps import ScoutContext


class NoJobs:
    name = "none"

    def supports_country(self, country: str) -> bool:
        return True

    async def search(self, query: JobQuery) -> JobPage:
        return JobPage(postings=[], total_available=0)


class NoModels:
    async def structured(self, schema: Any, messages: Sequence[Any], *, task: str) -> Any:
        raise AssertionError(f"unexpected model call: {task}")

    def with_tools(self, tools: Sequence[Any]) -> Any:
        raise AssertionError("unexpected tool-model call")


def fake_settings(**overrides: Any) -> Settings:
    # No broadening by default, so graph tests that are not about it stay short. Batch and
    # search budgets are pinned so tests keep their numbers when the shipped defaults change.
    base: dict[str, Any] = {
        "checkpointer": "memory",
        "llm_fallback": None,
        "max_broaden_retries": 0,
        "batch_token_budget": 12000,
        "adzuna_max_calls_per_run": 15,
    }
    base.update(overrides)
    return Settings(_env_file=None, **base)  # type: ignore[call-arg]


def make_context(**settings_overrides: Any) -> ScoutContext:
    return ScoutContext(
        settings=fake_settings(**settings_overrides), jobs=NoJobs(), models=NoModels()
    )


class ScriptedModels:
    """Answers structured calls from a per-task script. Hand-written, not recorded output.

    Each entry is a value to return or an exception to raise. Every call is logged in `calls`.
    Tasks listed in ``unavailable`` and absent from the script act like a model that is down,
    so graph tests about earlier steps can run to the end without scripting the analysis.
    """

    def __init__(
        self,
        script: dict[str, list[Any]],
        tool_turns: list[Any] | None = None,
        unavailable: frozenset[str] = frozenset({"analyse", "merge_skills", "brief"}),
    ) -> None:
        self.script = {task: list(steps) for task, steps in script.items()}
        self.unavailable = unavailable
        self.calls: list[tuple[str, list[Any]]] = []
        self.tool_turns = list(tool_turns or [])
        self.tool_inputs: list[list[Any]] = []

    async def structured(self, schema: Any, messages: Sequence[Any], *, task: str) -> Any:
        from scout.ports.llm import StructuredResult

        self.calls.append((task, list(messages)))
        if task not in self.script and task in self.unavailable:
            from scout.ports.llm import StructuredOutputError

            raise StructuredOutputError(f"{task} is not scripted")
        steps = self.script.get(task)
        if not steps:
            raise AssertionError(f"no scripted answer left for {task}")
        step = steps.pop(0)
        if isinstance(step, Exception):
            raise step
        return StructuredResult(value=schema.model_validate(step), model="scripted", attempts=1)

    def with_tools(self, tools: Sequence[Any]) -> Any:
        from langchain_core.runnables import RunnableLambda

        async def turn(messages: list[Any]) -> Any:
            self.tool_inputs.append(list(messages))
            if not self.tool_turns:  # nothing scripted: the model says it is done
                from langchain_core.messages import AIMessage

                return AIMessage(content="Done.")
            step = self.tool_turns.pop(0)
            if isinstance(step, Exception):
                raise step
            return step

        return RunnableLambda(lambda m: None, afunc=turn)


class ScriptedJobs:
    """Returns pages from a dict keyed by (what, page). Unknown searches return nothing."""

    name = "scripted"

    def __init__(self, pages: dict[tuple[str, int], Any] | None = None) -> None:
        self.pages = pages or {}
        self.queries: list[Any] = []

    def supports_country(self, country: str) -> bool:
        return True

    async def search(self, query: JobQuery) -> JobPage:
        self.queries.append(query)
        step = self.pages.get((query.what, query.page), JobPage(postings=[], total_available=0))
        if isinstance(step, Exception):
            raise step
        return step  # type: ignore[no-any-return]


def context_with(models: Any, jobs: Any = None, **settings_overrides: Any) -> ScoutContext:
    return ScoutContext(
        settings=fake_settings(**settings_overrides), jobs=jobs or NoJobs(), models=models
    )


def plan_for(parsed: dict[str, Any]) -> dict[str, Any]:
    """A minimal search plan answer for a parsed request."""
    return {
        "title_variants": [parsed["role"]],
        "location": parsed["location"],
        "country_code": parsed["country_code"],
    }
