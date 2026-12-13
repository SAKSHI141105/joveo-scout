"""Adzuna job search adapter: the only file that knows Adzuna's URL and field names.

Reliability rules:
- every request has a timeout;
- 429, 5xx, timeouts and unreadable JSON are retried up to 3 attempts in total, waiting
  for Retry-After when Adzuna sends it, otherwise 1s, 2s, 4s with a little jitter;
- 401, 403 and 400 are not retried, because retrying cannot fix them;
- a per-run budget caps how many searches one run can make.
Error messages never include the request URL, because Adzuna puts the key in it.
"""

from __future__ import annotations

import asyncio
import random
from collections.abc import Awaitable, Callable
from datetime import datetime
from typing import Any

import httpx
from tenacity import (
    AsyncRetrying,
    RetryCallState,
    retry_if_exception,
    stop_after_attempt,
)

from scout.domain.models import ADZUNA_COUNTRIES, JobPage, JobQuery, Posting
from scout.logging import get_logger
from scout.ports.jobs import JobsProviderError

log = get_logger(__name__)

BASE_URL = "https://api.adzuna.com/v1/api/jobs"
MAX_ATTEMPTS = 3
MAX_RETRY_AFTER_SECONDS = 20.0
RETRYABLE = {"rate_limited", "timeout", "server_error", "bad_response"}


class _Retryable(JobsProviderError):
    def __init__(self, kind: Any, message: str, retry_after: float | None = None) -> None:
        super().__init__(kind, message)
        self.retry_after = retry_after


def _wait(state: RetryCallState) -> float:
    exc = state.outcome.exception() if state.outcome else None
    if isinstance(exc, _Retryable) and exc.retry_after is not None:
        return min(exc.retry_after, MAX_RETRY_AFTER_SECONDS)
    base = 2.0 ** (state.attempt_number - 1)  # 1, 2, 4
    return float(base + random.uniform(0, 0.25 * base))


def _retry_after(response: httpx.Response) -> float | None:
    value = response.headers.get("Retry-After")
    try:
        return float(value) if value is not None else None
    except ValueError:
        return None


def _parse_date(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _number(value: Any) -> float | None:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def to_posting(item: dict[str, Any], country: str, query: str) -> Posting | None:
    """Map one Adzuna result to a Posting. Returns None when the item has no id or title."""
    if not item.get("id") or not item.get("title"):
        return None
    company = item.get("company") or {}
    location = item.get("location") or {}
    return Posting(
        id=f"adzuna:{item['id']}",
        title=str(item["title"]).strip(),
        company=(company.get("display_name") or None) if isinstance(company, dict) else None,
        location=(location.get("display_name") or "") if isinstance(location, dict) else "",
        created_at=_parse_date(item.get("created")),
        url=str(item.get("redirect_url") or ""),
        snippet=str(item.get("description") or "").strip(),
        salary_min=_number(item.get("salary_min")),
        salary_max=_number(item.get("salary_max")),
        # Adzuna sends "1" or "0" as a string; when "1" the figure is Adzuna's estimate.
        salary_is_predicted=str(item.get("salary_is_predicted", "0")) == "1",
        currency=ADZUNA_COUNTRIES.get(country, ""),
        contract_time=item.get("contract_time"),
        contract_type=item.get("contract_type"),
        query=query,
    )


class AdzunaJobs:
    """The `JobsProvider` port for Adzuna."""

    name = "adzuna"

    def __init__(
        self,
        app_id: str,
        app_key: str,
        *,
        timeout: float = 10.0,
        max_calls: int = 15,
        client: httpx.AsyncClient | None = None,
        sleep: Callable[[float], Awaitable[None]] | None = None,
        base_url: str = BASE_URL,
    ) -> None:
        self._app_id = app_id
        self._app_key = app_key
        self._timeout = timeout
        self.max_calls = max_calls
        self.calls_made = 0
        self._client = client
        self._sleep = sleep
        self._base_url = base_url.rstrip("/")

    def supports_country(self, country: str) -> bool:
        return country.lower() in ADZUNA_COUNTRIES

    @property
    def calls_left(self) -> int:
        return max(0, self.max_calls - self.calls_made)

    async def search(self, query: JobQuery) -> JobPage:
        country = query.country.lower()
        if not self.supports_country(country):
            raise JobsProviderError("bad_request", f"Adzuna does not cover country '{country}'")
        if self.calls_made >= self.max_calls:
            raise JobsProviderError(
                "budget_exhausted", f"search budget of {self.max_calls} calls for this run is used"
            )
        self.calls_made += 1

        retrying = AsyncRetrying(
            stop=stop_after_attempt(MAX_ATTEMPTS),
            wait=_wait,
            retry=retry_if_exception(lambda e: isinstance(e, _Retryable)),
            reraise=True,
            sleep=self._sleep or asyncio.sleep,
        )
        attempts = 0
        try:
            async for attempt in retrying:
                with attempt:
                    attempts += 1
                    data = await self._get(query, country)
        except _Retryable as exc:
            raise JobsProviderError(
                exc.kind, f"{exc} (after {attempts} attempts)", attempts=attempts
            ) from None

        results = data.get("results") or []
        postings = [p for item in results if (p := to_posting(item, country, query.what))]
        total = data.get("count")
        return JobPage(postings=postings, total_available=total if isinstance(total, int) else None)

    async def _get(self, query: JobQuery, country: str) -> dict[str, Any]:
        url = f"{self._base_url}/{country}/search/{query.page}"
        params: dict[str, str | int] = {
            "app_id": self._app_id,
            "app_key": self._app_key,
            "results_per_page": query.results_per_page,
            "what": query.what,
            "max_days_old": query.max_days_old,
            "content-type": "application/json",
        }
        if query.where:
            params["where"] = query.where
        try:
            if self._client is not None:
                response = await self._client.get(url, params=params, timeout=self._timeout)
            else:
                async with httpx.AsyncClient(timeout=self._timeout) as client:
                    response = await client.get(url, params=params)
        except httpx.TimeoutException:
            raise _Retryable(
                "timeout", f"Adzuna did not answer within {self._timeout:g}s"
            ) from None
        except httpx.TransportError as exc:
            raise _Retryable(
                "server_error", f"network error reaching Adzuna: {type(exc).__name__}"
            ) from None

        status = response.status_code
        if status == 429:
            raise _Retryable(
                "rate_limited", "Adzuna rate limit hit (HTTP 429)", _retry_after(response)
            )
        if status >= 500:
            raise _Retryable("server_error", f"Adzuna server error (HTTP {status})")
        if status in (401, 403):
            raise JobsProviderError("auth", f"Adzuna rejected the keys (HTTP {status})")
        if status >= 400:
            raise JobsProviderError("bad_request", f"Adzuna rejected the search (HTTP {status})")
        try:
            data = response.json()
        except ValueError:
            raise _Retryable(
                "bad_response", "Adzuna returned a response that is not JSON"
            ) from None
        if not isinstance(data, dict):
            raise _Retryable("bad_response", "Adzuna returned an unexpected response shape")
        log.info("adzuna search", extra={"country": country, "what": query.what, "status": status})
        return data
