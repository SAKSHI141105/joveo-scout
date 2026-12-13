"""The LLM port: structured calls with retry and fallback, and a tool-calling model."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Generic, Protocol, TypeVar

from langchain_core.messages import BaseMessage
from langchain_core.runnables import Runnable
from langchain_core.tools import BaseTool
from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class StructuredOutputError(Exception):
    """Every model and every retry failed to produce valid structured output."""


@dataclass
class StructuredResult(Generic[T]):
    value: T
    model: str
    attempts: int
    notes: list[str] = field(default_factory=list)  # e.g. "fallback model used for X"


class ChatModels(Protocol):
    async def structured(
        self, schema: type[T], messages: Sequence[BaseMessage], *, task: str
    ) -> StructuredResult[T]: ...

    def with_tools(self, tools: Sequence[BaseTool]) -> Runnable[Any, Any]: ...
