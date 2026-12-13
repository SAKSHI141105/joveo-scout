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


def test_settings(**overrides: Any) -> Settings:
    base: dict[str, Any] = {"checkpointer": "memory", "llm_fallback": None}
    base.update(overrides)
    return Settings(_env_file=None, **base)  # type: ignore[call-arg]


def make_context(**settings_overrides: Any) -> ScoutContext:
    return ScoutContext(
        settings=test_settings(**settings_overrides), jobs=NoJobs(), models=NoModels()
    )
