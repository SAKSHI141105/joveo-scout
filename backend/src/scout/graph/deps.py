"""Runtime context: the dependencies nodes and the tool need.

Passed with `graph.ainvoke(..., context=ScoutContext(...))`. Not stored in checkpoints,
so a paused run can be resumed with fresh clients (or fakes in tests).
"""

from __future__ import annotations

from dataclasses import dataclass

from scout.config import Settings
from scout.ports.jobs import JobsProvider
from scout.ports.llm import ChatModels


@dataclass
class ScoutContext:
    settings: Settings
    jobs: JobsProvider
    models: ChatModels


def build_context(settings: Settings) -> ScoutContext:
    """Real clients for a run. Fails fast, naming any missing key."""
    from scout.adapters.llm_factory import ModelSet

    return ScoutContext(
        settings=settings, jobs=_jobs(settings), models=ModelSet.from_settings(settings)
    )


def _jobs(settings: Settings) -> JobsProvider:
    from scout.adapters.adzuna import AdzunaJobs

    settings.require_adzuna()
    return AdzunaJobs(
        settings.adzuna_app_id,
        settings.adzuna_app_key.get_secret_value(),
        timeout=settings.adzuna_timeout_seconds,
        max_calls=settings.adzuna_max_calls_per_run,
    )
