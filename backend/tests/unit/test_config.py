import json
import logging

import pytest
from pydantic import SecretStr, ValidationError

from scout.config import ConfigError, Settings
from scout.logging import JsonFormatter, bind_run, redact


def make(**kwargs: object) -> Settings:
    # _env_file=None keeps the developer's real .env out of tests.
    return Settings(_env_file=None, **kwargs)  # type: ignore[call-arg]


def test_missing_adzuna_key_names_the_variable() -> None:
    settings = make(adzuna_app_id="abc")
    with pytest.raises(ConfigError, match="ADZUNA_APP_KEY"):
        settings.require_adzuna()


def test_missing_primary_llm_key_names_the_variable() -> None:
    settings = make(llm_primary="google_genai:gemini-2.5-flash", google_api_key=None)
    with pytest.raises(ConfigError, match="GOOGLE_API_KEY"):
        settings.require_llm()


def test_ollama_needs_no_key() -> None:
    make(llm_primary="ollama:llama3.1").require_llm()


def test_unknown_provider_is_rejected() -> None:
    with pytest.raises(ValidationError, match="unknown provider"):
        make(llm_primary="madeup:model")


def test_secrets_do_not_leak_in_repr() -> None:
    settings = make(adzuna_app_key=SecretStr("super-secret-value"))
    assert "super-secret-value" not in repr(settings)
    assert "super-secret-value" not in str(settings.model_dump())


def test_empty_fallback_means_no_fallback() -> None:
    assert make(llm_fallback="").llm_fallback is None


def test_redact_masks_key_params() -> None:
    url = "https://api.adzuna.com/v1/api/jobs/in/search/1?app_id=1234&app_key=abcd&what=x"
    assert (
        redact(url)
        == "https://api.adzuna.com/v1/api/jobs/in/search/1?app_id=***&app_key=***&what=x"
    )


def test_json_log_line_carries_ids_and_redacts() -> None:
    record = logging.LogRecord("t", logging.INFO, __file__, 1, "GET ?app_key=xyz", None, None)
    with bind_run("run-1", "thread-9"):
        line = json.loads(JsonFormatter().format(record))
    assert line["run_id"] == "run-1"
    assert line["thread_id"] == "thread-9"
    assert "xyz" not in line["msg"]
