import json
from pathlib import Path

import httpx
import pytest
import respx

from scout.adapters.adzuna import BASE_URL, AdzunaJobs
from scout.domain.models import JobQuery
from scout.ports.jobs import JobsProviderError

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "adzuna" / "synthetic_search_in.json"
URL = f"{BASE_URL}/in/search/1"
FAKE_KEY = "fake-key-for-tests"  # pragma: allowlist secret
QUERY = JobQuery(what="data analyst", where="Bangalore", country="in")


class Sleeps:
    def __init__(self) -> None:
        self.waits: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.waits.append(seconds)


def make(max_calls: int = 15) -> tuple[AdzunaJobs, Sleeps]:
    sleeps = Sleeps()
    return AdzunaJobs("id", FAKE_KEY, max_calls=max_calls, sleep=sleeps), sleeps


@respx.mock
async def test_maps_fields_including_predicted_salary() -> None:
    route = respx.get(URL).mock(
        return_value=httpx.Response(200, json=json.loads(FIXTURE.read_text()))
    )
    jobs, _ = make()
    page = await jobs.search(QUERY)

    assert page.total_available == 1834
    assert [p.id for p in page.postings] == [
        "adzuna:1000000001",
        "adzuna:1000000002",
        "adzuna:1000000003",
    ]
    first, second, third = page.postings
    assert first.company == "Example Analytics Pvt Ltd"
    assert first.salary_min == 600000 and first.salary_is_predicted is False
    assert first.currency == "INR" and first.query == "data analyst"
    assert first.created_at is not None and first.created_at.year == 2026
    assert second.salary_is_predicted is True
    assert third.company is None and third.created_at is None and third.salary_min is None

    sent = route.calls.last.request.url.params
    assert sent["what"] == "data analyst" and sent["where"] == "Bangalore"
    assert sent["results_per_page"] == "50" and sent["max_days_old"] == "30"


@respx.mock
async def test_429_retries_then_reports() -> None:
    respx.get(URL).mock(return_value=httpx.Response(429, headers={"Retry-After": "3"}))
    jobs, sleeps = make()
    with pytest.raises(JobsProviderError) as info:
        await jobs.search(QUERY)
    assert info.value.kind == "rate_limited" and info.value.attempts == 3
    assert sleeps.waits == [3.0, 3.0]  # Retry-After honoured between the 3 attempts
    assert FAKE_KEY not in str(info.value)


@respx.mock
async def test_429_then_success() -> None:
    respx.get(URL).mock(
        side_effect=[httpx.Response(429), httpx.Response(200, json={"count": 0, "results": []})]
    )
    jobs, sleeps = make()
    page = await jobs.search(QUERY)
    assert page.postings == [] and page.total_available == 0
    assert len(sleeps.waits) == 1 and 1.0 <= sleeps.waits[0] <= 1.25


@respx.mock
async def test_timeout() -> None:
    respx.get(URL).mock(side_effect=httpx.ReadTimeout("slow"))
    jobs, sleeps = make()
    with pytest.raises(JobsProviderError) as info:
        await jobs.search(QUERY)
    assert info.value.kind == "timeout"
    assert len(sleeps.waits) == 2


@respx.mock
async def test_server_error_then_bad_json_then_ok() -> None:
    respx.get(URL).mock(
        side_effect=[
            httpx.Response(503),
            httpx.Response(200, text="<html>oops</html>"),
            httpx.Response(200, json={"count": 1, "results": []}),
        ]
    )
    jobs, _ = make()
    page = await jobs.search(QUERY)
    assert page.total_available == 1


@respx.mock
async def test_server_error_reports_status() -> None:
    respx.get(URL).mock(return_value=httpx.Response(502))
    jobs, _ = make()
    with pytest.raises(JobsProviderError, match="HTTP 502"):
        await jobs.search(QUERY)


@respx.mock
async def test_auth_error_is_not_retried() -> None:
    route = respx.get(URL).mock(return_value=httpx.Response(401))
    jobs, sleeps = make()
    with pytest.raises(JobsProviderError) as info:
        await jobs.search(QUERY)
    assert info.value.kind == "auth"
    assert route.call_count == 1 and sleeps.waits == []


@respx.mock
async def test_budget_refuses_extra_calls() -> None:
    respx.get(URL).mock(return_value=httpx.Response(200, json={"count": 0, "results": []}))
    jobs, _ = make(max_calls=2)
    await jobs.search(QUERY)
    await jobs.search(QUERY)
    assert jobs.calls_left == 0
    with pytest.raises(JobsProviderError) as info:
        await jobs.search(QUERY)
    assert info.value.kind == "budget_exhausted"


async def test_unsupported_country() -> None:
    jobs, _ = make()
    with pytest.raises(JobsProviderError, match="does not cover"):
        await jobs.search(JobQuery(what="x", where="", country="jp"))
