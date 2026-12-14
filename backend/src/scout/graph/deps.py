"""Runtime context: the dependencies nodes and the tool need.

Passed with `graph.ainvoke(..., context=ScoutContext(...))`. Not stored in checkpoints,
so a paused run can be resumed with fresh clients (or fakes in tests).
"""

from __future__ import annotations

from dataclasses import dataclass

from scout.config import Settings
from scout.ports.fx import FxRates
from scout.ports.jobs import JobsProvider
from scout.ports.llm import ChatModels


@dataclass
class ScoutContext:
    settings: Settings
    jobs: JobsProvider
    models: ChatModels
    fx: FxRates | None = None
    demo: bool = False


def build_context(settings: Settings) -> ScoutContext:
    """Real clients for a run. Fails fast, naming any missing key."""
    from scout.adapters.llm_factory import ModelSet

    if settings.demo_mode:
        from scout.adapters.demo import DemoJobs, DemoModels

        return ScoutContext(
            settings=settings,
            jobs=DemoJobs(),
            models=DemoModels(settings.demo_delay_seconds),
            demo=True,
        )

    return ScoutContext(
        settings=settings,
        jobs=_jobs(settings),
        models=ModelSet.from_settings(settings),
        fx=_fx(settings),
    )


def _fx(settings: Settings) -> FxRates | None:
    if not settings.fx_enabled:
        return None
    from scout.adapters.fx_frankfurter import FrankfurterFx

    return FrankfurterFx(settings.fx_base_url, timeout=settings.fx_timeout_seconds)


def _jobs(settings: Settings) -> JobsProvider:
    from scout.adapters.adzuna import AdzunaJobs

    settings.require_adzuna()
    return AdzunaJobs(
        settings.adzuna_app_id,
        settings.adzuna_app_key.get_secret_value(),
        timeout=settings.adzuna_timeout_seconds,
        max_calls=settings.adzuna_max_calls_per_run,
    )
