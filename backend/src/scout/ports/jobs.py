"""The jobs data port. The agent depends on this interface, never on Adzuna directly."""

from __future__ import annotations

from typing import Literal, Protocol

from scout.domain.models import JobPage, JobQuery

ErrorKind = Literal[
    "rate_limited",
    "timeout",
    "server_error",
    "auth",
    "bad_request",
    "bad_response",
    "budget_exhausted",
]


class JobsProviderError(Exception):
    """A provider call failed after its retries. `kind` lets callers explain it plainly."""

    def __init__(self, kind: ErrorKind, message: str, attempts: int = 1) -> None:
        super().__init__(message)
        self.kind = kind
        self.attempts = attempts


class JobsProvider(Protocol):
    name: str

    def supports_country(self, country: str) -> bool: ...

    async def search(self, query: JobQuery) -> JobPage: ...
