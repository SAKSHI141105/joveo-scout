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
