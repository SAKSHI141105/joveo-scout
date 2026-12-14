"""Keys can come from plain environment variables, as Codespaces secrets do, with no .env."""

from __future__ import annotations

from pathlib import Path

import pytest

from scout.config import Settings


def test_keys_from_environment_without_env_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)  # no .env here or one level up
    monkeypatch.setenv("ADZUNA_APP_ID", "id-from-env")
    monkeypatch.setenv("ADZUNA_APP_KEY", "key-from-env")
    monkeypatch.setenv("GROQ_API_KEY", "groq-from-env")
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    for var in ("LLM_PRIMARY", "LLM_FALLBACK"):
        monkeypatch.delenv(var, raising=False)

    settings = Settings()

    settings.require_adzuna()
    settings.require_llm()
    assert settings.adzuna_app_id == "id-from-env"
    assert settings.adzuna_app_key.get_secret_value() == "key-from-env"
    assert settings.llm_primary == "groq:openai/gpt-oss-120b"
    assert settings.groq_api_key is not None
    assert settings.groq_api_key.get_secret_value() == "groq-from-env"
    assert settings.google_api_key is None
