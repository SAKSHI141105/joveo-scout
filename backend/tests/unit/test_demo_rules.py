"""The demo adapter's rules: places, questions and made-up postings."""

from __future__ import annotations

from scout.adapters.demo import DemoJobs, country_of, skills_for
from scout.domain.models import JobQuery


def test_country_of_reads_known_places() -> None:
    assert country_of("Bangalore") == "in"
    assert country_of("Austin, Texas") == "us"
    assert country_of("London") == "gb"
    assert country_of("Atlantis") is None


def test_skills_follow_the_role() -> None:
    assert "SQL" in skills_for("Data Analyst")
    assert "Docker" in skills_for("Software Engineer")


async def test_demo_postings_are_stable_and_labelled() -> None:
    query = JobQuery(what="Data Analyst", where="Bangalore", country="in")
    first = await DemoJobs().search(query)
    again = await DemoJobs().search(query)
    assert [p.id for p in first.postings] == [p.id for p in again.postings]
    assert all(p.id.startswith("demo:") for p in first.postings)
    assert all("Made-up demo posting" in p.snippet for p in first.postings)
    assert {p.currency for p in first.postings} == {"INR"}
    assert (await DemoJobs().search(query.model_copy(update={"page": 2}))).postings == []


async def test_demo_delay_pauses_each_model_step(monkeypatch) -> None:
    from scout.adapters import demo

    waits: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        waits.append(seconds)

    monkeypatch.setattr(demo.asyncio, "sleep", fake_sleep)
    await demo.DemoModels(2.5)._pause()
    await demo.DemoModels()._pause()
    assert waits == [2.5]


def test_demo_delay_is_never_negative() -> None:
    from scout.adapters.demo import DemoModels

    assert DemoModels(-1).delay_seconds == 0.0
