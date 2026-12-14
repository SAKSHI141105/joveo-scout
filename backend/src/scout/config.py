"""Typed settings loaded from environment variables and `.env`.

Why a settings object: every tunable number (retries, thresholds, budgets) lives in one
place, is validated at startup, and keys are `SecretStr` so they never print in logs.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

KNOWN_PROVIDERS = frozenset({"google_genai", "groq", "ollama", "anthropic", "openai"})

# Which env var holds the key for each provider. Ollama runs locally and needs none.
PROVIDER_KEY_VARS: dict[str, str] = {
    "google_genai": "GOOGLE_API_KEY",
    "groq": "GROQ_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "openai": "OPENAI_API_KEY",
}


class ConfigError(RuntimeError):
    """Raised when required configuration is missing. The message names the variable."""


def provider_of(model: str) -> str:
    """Return the provider part of a `provider:model` string."""
    return model.split(":", 1)[0]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Jobs data
    adzuna_app_id: str = ""
    adzuna_app_key: SecretStr = SecretStr("")
    # Adzuna's free plan allows only a few calls, so each run uses at most this many.
    adzuna_max_calls_per_run: int = 6
    adzuna_timeout_seconds: float = 10.0

    # Currency conversion (free, no key). Off keeps salaries in the local currency.
    fx_enabled: bool = True
    fx_base_url: str = "https://api.frankfurter.dev/v1"
    fx_timeout_seconds: float = 10.0

    # Demo mode: made-up postings and fixed rules, no keys needed. Never real data.
    demo_mode: bool = False
    # Demo only: seconds each made-up model step waits, to preview the waiting screen.
    demo_delay_seconds: float = 0.0

    # LLMs. Groq's free tier runs both gpt-oss models with one GROQ_API_KEY.
    llm_primary: str = "groq:openai/gpt-oss-120b"
    llm_fallback: str | None = "groq:openai/gpt-oss-20b"
    llm_temperature: float = 0.0
    llm_timeout_seconds: float = 90.0
    # Reasoning effort for gpt-oss models: "low" keeps runs inside free per-minute limits.
    llm_reasoning_effort: str | None = "low"
    google_api_key: SecretStr | None = None
    groq_api_key: SecretStr | None = None
    anthropic_api_key: SecretStr | None = None
    openai_api_key: SecretStr | None = None
    ollama_base_url: str | None = None

    # Agent behaviour
    min_relevant_postings: int = 30
    max_broaden_retries: int = 2
    max_clarify_rounds: int = 2
    batch_threshold: int = 200
    # Tokens of posting text per analysis call. Groq's free tier allows 8000 tokens a minute
    # for gpt-oss-120b, prompt included, so 4000 leaves room for the prompt and the answer.
    batch_token_budget: int = 4000
    max_tool_calls_per_round: int = 8
    max_postings_to_analyse: int = 600
    # Parallel batch calls at once; keeps free-tier rate limits happy.
    llm_max_concurrency: int = 1
    require_plan_approval: bool = False

    # Analysis thresholds (tune after looking at real runs)
    min_disclosed_salaries: int = 5
    salary_outlier_factor: float = 5.0
    confidence_high_n: int = 30
    confidence_medium_n: int = 10
    salary_dispersion_max: float = 0.6
    skill_share_min: float = 0.25
    demand_min_employers: int = 5
    fresh_days: int = 30
    outlook_hard_fresh_min: int = 20
    outlook_hard_stale_min: float = 0.4
    outlook_hard_dispersion_min: float = 0.6
    outlook_competitive_breadth_min: int = 15
    outlook_competitive_top3_max: float = 0.5
    outlook_competitive_fresh_min: int = 50

    # Persistence
    checkpointer: Literal["memory", "sqlite"] = "sqlite"
    sqlite_path: Path = Path("./data/scout.sqlite")
    store_path: Path = Path("./data/memory.sqlite")
    output_dir: Path = Path("./out")

    # API
    api_cors_origins: str = "http://localhost:3000"

    log_level: str = "INFO"

    @field_validator("llm_primary", "llm_fallback")
    @classmethod
    def _known_provider(cls, value: str | None) -> str | None:
        if value in (None, ""):
            return None
        if ":" not in value:
            raise ValueError(f"model must look like 'provider:model', got {value!r}")
        provider = provider_of(value)
        if provider not in KNOWN_PROVIDERS:
            raise ValueError(f"unknown provider {provider!r}; use one of {sorted(KNOWN_PROVIDERS)}")
        return value

    def key_for(self, provider: str) -> SecretStr | None:
        """The API key for a provider, or None when the provider needs none."""
        var = PROVIDER_KEY_VARS.get(provider)
        if var is None:
            return None
        key: SecretStr | None = getattr(self, var.lower())
        return key

    def require_adzuna(self) -> None:
        """Fail fast, naming the missing variable, before any network call."""
        missing = [
            name
            for name, value in (
                ("ADZUNA_APP_ID", self.adzuna_app_id),
                ("ADZUNA_APP_KEY", self.adzuna_app_key.get_secret_value()),
            )
            if not value
        ]
        if missing:
            them = "them" if len(missing) > 1 else "it"
            raise ConfigError(
                f"Missing {', '.join(missing)}. Add {them} to .env or to your host's settings."
            )

    def require_llm(self) -> None:
        """Check the primary model's key. A missing fallback key only disables the fallback."""
        provider = provider_of(self.llm_primary)
        var = PROVIDER_KEY_VARS.get(provider)
        key = self.key_for(provider)
        if var is not None and (key is None or not key.get_secret_value()):
            raise ConfigError(
                f"Missing {var} for LLM_PRIMARY={self.llm_primary}. "
                "Add it to .env or to your host's settings."
            )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Settings are read once per process."""
    return Settings()
