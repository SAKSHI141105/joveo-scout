"""Build the primary and fallback chat models, and make structured calls reliable.

`structured()` tries, in order:
  1. the primary model;
  2. the primary model again, told exactly what was wrong with its last answer;
  3. the same two steps on the fallback model;
and raises StructuredOutputError if none of them gives valid output. A provider error
(429, 5xx, timeout) skips straight to the next model, because the provider client has
already retried it.

On Groq's gpt-oss models, structured calls use Groq's JSON schema response format instead
of tool calling. With tool calling these models often named a tool that was not offered,
sent arguments that were not valid JSON, or skipped the required tool call.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, TypeVar

from langchain.chat_models import init_chat_model
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import BaseMessage, HumanMessage
from langchain_core.runnables import Runnable
from langchain_core.tools import BaseTool
from pydantic import BaseModel

from scout.config import Settings, provider_of
from scout.logging import get_logger
from scout.ports.llm import StructuredOutputError, StructuredResult

T = TypeVar("T", bound=BaseModel)

log = get_logger(__name__)

PROVIDER_RETRIES = 2  # retries inside the provider client for 429 and 5xx
MAX_FEEDBACK_CHARS = 600

# Plain names for the steps, used in the brief's caveats.
TASK_NAMES = {
    "intake": "reading the request",
    "clarity": "checking the request",
    "plan": "planning the search",
    "broaden": "widening the search",
    "analyse": "reading the postings",
    "merge_skills": "merging skill spellings",
    "brief": "writing the brief",
}


def uses_json_schema(model: str) -> bool:
    """Groq gpt-oss models support Groq's structured output format."""
    return provider_of(model) == "groq" and "gpt-oss" in model


def fallback_note(task: str) -> str:
    step = TASK_NAMES.get(task, task.replace("_", " "))
    return f"The main model failed while {step}, so the backup model was used."


def _init(model: str, settings: Settings) -> BaseChatModel:
    kwargs: dict[str, Any] = {
        "temperature": settings.llm_temperature,
        "timeout": settings.llm_timeout_seconds,
        "max_retries": PROVIDER_RETRIES,
    }
    key = settings.key_for(provider_of(model))
    if key is not None:
        kwargs["api_key"] = key.get_secret_value()
    if provider_of(model) == "ollama" and settings.ollama_base_url:
        kwargs["base_url"] = settings.ollama_base_url
    if uses_json_schema(model) and settings.llm_reasoning_effort:
        # Less hidden reasoning means fewer tokens against Groq's per-minute limit.
        kwargs["reasoning_effort"] = settings.llm_reasoning_effort
    built = init_chat_model(model, **kwargs)
    if not isinstance(built, BaseChatModel):  # pragma: no cover, configurable models unused
        raise TypeError(f"unexpected model type for {model}")
    return built


def _has_key(model: str, settings: Settings) -> bool:
    provider = provider_of(model)
    if provider == "ollama":
        return True
    key = settings.key_for(provider)
    return key is not None and bool(key.get_secret_value())


def _short(error: object) -> str:
    text = " ".join(str(error).split())
    return text[:MAX_FEEDBACK_CHARS]


class ModelSet:
    """The `ChatModels` port, backed by LangChain chat models."""

    def __init__(
        self,
        primary: BaseChatModel,
        primary_name: str,
        fallback: BaseChatModel | None = None,
        fallback_name: str | None = None,
    ) -> None:
        self.primary = primary
        self.primary_name = primary_name
        self.fallback = fallback
        self.fallback_name = fallback_name

    @classmethod
    def from_settings(cls, settings: Settings) -> ModelSet:
        settings.require_llm()
        primary = _init(settings.llm_primary, settings)
        fallback = None
        fallback_name = settings.llm_fallback
        if fallback_name and _has_key(fallback_name, settings):
            fallback = _init(fallback_name, settings)
        elif fallback_name:
            log.warning("fallback model disabled: no key for %s", fallback_name)
            fallback_name = None
        return cls(primary, settings.llm_primary, fallback, fallback_name)

    def _models(self) -> list[tuple[str, BaseChatModel]]:
        models = [(self.primary_name, self.primary)]
        if self.fallback is not None and self.fallback_name:
            models.append((self.fallback_name, self.fallback))
        return models

    async def structured(
        self, schema: type[T], messages: Sequence[BaseMessage], *, task: str
    ) -> StructuredResult[T]:
        attempts = 0
        failures: list[str] = []
        for index, (name, model) in enumerate(self._models()):
            if uses_json_schema(name):
                runnable = model.with_structured_output(
                    schema, method="json_schema", strict=False, include_raw=True
                )
            else:
                runnable = model.with_structured_output(schema, include_raw=True)
            history = list(messages)
            for _try in range(2):
                attempts += 1
                try:
                    out = await runnable.ainvoke(history)
                except Exception as exc:  # provider error: go to the next model
                    failures.append(f"{name}: {type(exc).__name__}: {_short(exc)}")
                    log.warning(
                        "llm call failed: %s",
                        failures[-1],
                        extra={"task": task, "model": name},
                    )
                    break
                value, problem = _read(out, schema)
                if value is not None:
                    # The raw provider error stays in the log; the brief gets a plain line.
                    notes = [fallback_note(task)] if index > 0 else []
                    return StructuredResult(value=value, model=name, attempts=attempts, notes=notes)
                failures.append(f"{name}: {problem}")
                history = [
                    *messages,
                    HumanMessage(
                        content=(
                            "Your previous answer did not match the required schema. "
                            f"Problem: {problem}. Answer again with output that matches "
                            "the schema exactly."
                        )
                    ),
                ]
        raise StructuredOutputError(f"{task}: every model failed. " + " | ".join(failures))

    def with_tools(self, tools: Sequence[BaseTool]) -> Runnable[Any, Any]:
        bound = self.primary.bind_tools(tools)
        if self.fallback is None:
            return bound
        return bound.with_fallbacks([self.fallback.bind_tools(tools)])


def _read(out: Any, schema: type[T]) -> tuple[T | None, str]:
    """Pull the parsed value out of an include_raw result, or say what went wrong."""
    if not isinstance(out, dict):
        return None, f"unexpected result type {type(out).__name__}"
    parsed = out.get("parsed")
    if isinstance(parsed, schema):
        return parsed, ""
    if parsed is not None:
        try:
            return schema.model_validate(parsed), ""
        except Exception as exc:
            return None, _short(exc)
    error = out.get("parsing_error")
    if error is not None:
        return None, _short(error)
    return None, "no structured output was returned"
