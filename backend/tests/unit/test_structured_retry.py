from collections.abc import Sequence
from typing import Any

import pytest
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.runnables import RunnableLambda
from pydantic import BaseModel, ValidationError

from scout.adapters.llm_factory import ModelSet
from scout.config import ConfigError
from scout.ports.llm import StructuredOutputError
from tests.fakes.context import fake_settings


class Answer(BaseModel):
    label: str
    count: int


def bad_output() -> dict[str, Any]:
    try:
        Answer.model_validate({"label": "x", "count": "many"})
    except ValidationError as exc:
        return {"raw": AIMessage(content=""), "parsed": None, "parsing_error": exc}
    raise AssertionError


def good_output() -> dict[str, Any]:
    return {
        "raw": AIMessage(content=""),
        "parsed": Answer(label="ok", count=3),
        "parsing_error": None,
    }


class ScriptedModel(GenericFakeChatModel):
    """Returns scripted structured results in order; records what it was sent."""

    script: list[Any]
    seen: list[list[BaseMessage]]

    def __init__(self, script: list[Any]) -> None:
        super().__init__(messages=iter([]), script=script, seen=[])  # type: ignore[call-arg]

    def with_structured_output(self, schema: Any, **kwargs: Any) -> Any:
        async def call(messages: Sequence[BaseMessage]) -> Any:
            self.seen.append(list(messages))
            step = self.script.pop(0)
            if isinstance(step, Exception):
                raise step
            return step

        return RunnableLambda(lambda m: None, afunc=call)


MSGS = [HumanMessage(content="hi")]
FAKE_KEY = "not-a-real-key"  # pragma: allowlist secret


async def test_first_try_succeeds() -> None:
    primary = ScriptedModel([good_output()])
    result = await ModelSet(primary, "p").structured(Answer, MSGS, task="t")
    assert result.value.count == 3
    assert (result.model, result.attempts, result.notes) == ("p", 1, [])


async def test_bad_json_once_then_retry_with_feedback() -> None:
    primary = ScriptedModel([bad_output(), good_output()])
    result = await ModelSet(primary, "p").structured(Answer, MSGS, task="t")
    assert result.attempts == 2 and result.model == "p"
    feedback = primary.seen[1][-1]
    assert "did not match the required schema" in str(feedback.content)
    assert "count" in str(feedback.content)  # the validation error is fed back


async def test_two_failures_use_fallback() -> None:
    primary = ScriptedModel([bad_output(), bad_output()])
    fallback = ScriptedModel([good_output()])
    result = await ModelSet(primary, "p", fallback, "f").structured(Answer, MSGS, task="intake")
    assert result.model == "f" and result.attempts == 3
    assert "fallback model f for intake" in result.notes[0]


async def test_provider_error_skips_to_fallback() -> None:
    primary = ScriptedModel([RuntimeError("429 rate limited")])
    fallback = ScriptedModel([good_output()])
    result = await ModelSet(primary, "p", fallback, "f").structured(Answer, MSGS, task="t")
    assert result.model == "f" and result.attempts == 2
    assert "429" in result.notes[0]


async def test_everything_fails_raises() -> None:
    primary = ScriptedModel([bad_output(), TimeoutError("slow")])
    fallback = ScriptedModel([bad_output(), bad_output()])
    with pytest.raises(StructuredOutputError) as info:
        await ModelSet(primary, "p", fallback, "f").structured(Answer, MSGS, task="brief")
    assert "brief" in str(info.value) and "TimeoutError" in str(info.value)


async def test_parsed_dict_is_validated() -> None:
    primary = ScriptedModel([{"raw": None, "parsed": {"label": "a", "count": 1}}])
    result = await ModelSet(primary, "p").structured(Answer, MSGS, task="t")
    assert result.value == Answer(label="a", count=1)


async def test_no_tool_call_counts_as_failure() -> None:
    primary = ScriptedModel([{"raw": AIMessage(content="sure!"), "parsed": None}, good_output()])
    result = await ModelSet(primary, "p").structured(Answer, MSGS, task="t")
    assert result.attempts == 2


def test_missing_primary_key_names_the_variable() -> None:
    with pytest.raises(ConfigError, match="GOOGLE_API_KEY"):
        ModelSet.from_settings(fake_settings())


def test_missing_fallback_key_disables_fallback() -> None:
    settings = fake_settings(
        google_api_key=FAKE_KEY, llm_fallback="groq:llama-3.3-70b-versatile", groq_api_key=None
    )
    models = ModelSet.from_settings(settings)
    assert models.fallback is None and models.fallback_name is None


def test_both_models_built_from_settings() -> None:
    settings = fake_settings(
        google_api_key=FAKE_KEY, llm_fallback="groq:llama-3.3-70b-versatile", groq_api_key=FAKE_KEY
    )
    models = ModelSet.from_settings(settings)
    assert models.primary_name == "google_genai:gemini-2.5-flash"
    assert models.fallback_name == "groq:llama-3.3-70b-versatile"
