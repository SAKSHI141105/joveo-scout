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
    base: dict[str, Any] = {"checkpointer": "memory", "llm_fallback": None}
    base.update(overrides)
    return Settings(_env_file=None, **base)  # type: ignore[call-arg]


def make_context(**settings_overrides: Any) -> ScoutContext:
    return ScoutContext(
        settings=fake_settings(**settings_overrides), jobs=NoJobs(), models=NoModels()
    )


class ScriptedModels:
    """Answers structured calls from a per-task script. Hand-written, not recorded output.

    Each entry is a value to return or an exception to raise. Every call is logged in `calls`.
    """

    def __init__(self, script: dict[str, list[Any]]) -> None:
        self.script = {task: list(steps) for task, steps in script.items()}
        self.calls: list[tuple[str, list[Any]]] = []

    async def structured(self, schema: Any, messages: Sequence[Any], *, task: str) -> Any:
        from scout.ports.llm import StructuredResult

        self.calls.append((task, list(messages)))
        steps = self.script.get(task)
        if not steps:
            raise AssertionError(f"no scripted answer left for {task}")
        step = steps.pop(0)
        if isinstance(step, Exception):
            raise step
        return StructuredResult(value=schema.model_validate(step), model="scripted", attempts=1)

    def with_tools(self, tools: Sequence[Any]) -> Any:
        raise AssertionError("unexpected tool-model call")


def context_with(models: Any, jobs: Any = None, **settings_overrides: Any) -> ScoutContext:
    return ScoutContext(
        settings=fake_settings(**settings_overrides), jobs=jobs or NoJobs(), models=models
    )
