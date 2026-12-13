"""Demo mode end to end: no keys, made-up postings, and every brief labelled as demo data."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest
from langgraph.checkpoint.memory import InMemorySaver

from scout.adapters.demo import DEMO_NOTE
from scout.api.app import create_app
from scout.cli import main
from scout.graph.builder import build_graph, make_serde
from scout.graph.deps import build_context
from tests.fakes.context import fake_settings
from tests.integration.test_api import parse


async def test_demo_run_over_http_asks_then_finishes_with_a_labelled_brief(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for var in ("ADZUNA_APP_ID", "ADZUNA_APP_KEY", "GOOGLE_API_KEY", "GROQ_API_KEY"):
        monkeypatch.delenv(var, raising=False)
    app = create_app(
        settings=fake_settings(demo_mode=True, max_broaden_retries=2),
        context_factory=build_context,
        graph=build_graph(checkpointer=InMemorySaver(serde=make_serde())),
    )
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            assert (await client.get("/api/health")).json() == {"ok": True, "demo": True}

            response = await client.post("/api/runs", json={"request": "Engineer, Texas"})
            events = parse(response.text)
            thread_id = events[0][1]["thread_id"]
            pending = events[-1][1]
            questions = pending["value"]["questions"]
            assert [q["id"] for q in questions] == ["r1q1", "r1q2"]
            assert "Software Engineer" in questions[0]["options"]

            resumed = await client.post(
                f"/api/runs/{thread_id}/resume",
                json={
                    "resume": {"r1q1": "Software Engineer", "r1q2": "Austin"},
                    "interrupt_id": pending["id"],
                },
            )
            done = parse(resumed.text)[-1][1]

    assert done["status"] == "done"
    brief = done["brief"]
    assert brief["demo"] is True
    assert (brief["role"], brief["location"]) == ("Software Engineer", "Austin")
    assert DEMO_NOTE in brief["run_notes"]["issues"]
    assert "Demo data" in done["markdown"]
    assert brief["figures"]


def test_cli_refuses_to_save_a_demo_run_as_a_sample(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["--demo", "run", "Data Analyst, Bangalore", "--out", "../samples/demo"])
    assert code == 2
    assert "samples must come from real runs" in capsys.readouterr().err


def test_cli_demo_run_writes_a_labelled_brief(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CHECKPOINTER", "memory")
    from scout.config import get_settings

    get_settings.cache_clear()
    try:
        code = main(["--demo", "run", "Data Analyst, Bangalore", "--out", str(tmp_path / "out")])
    finally:
        get_settings.cache_clear()
    assert code == 0
    text = (tmp_path / "out" / "brief.md").read_text()
    assert "made-up demo postings" in text
    assert "Demo data" in text


def test_demo_brief_carries_chart_data(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import json

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CHECKPOINTER", "memory")
    from scout.config import get_settings

    get_settings.cache_clear()
    try:
        assert main(["--demo", "run", "Data Analyst, Bangalore", "--out", "out"]) == 0
    finally:
        get_settings.cache_clear()
    charts = json.loads((tmp_path / "out" / "brief.json").read_text())["charts"]
    assert charts["skills"] and charts["skills"][0]["share"] > 0
    salary = charts["salary"]
    assert salary["minimum"] <= salary["p25"] <= salary["median"] <= salary["p75"]
    assert salary["p75"] <= salary["maximum"]
    assert charts["freshness"]["n_dated"] > 0
    seeker = charts["seeker"]["stats"]
    assert seeker["n_years_stated"] > 0
    assert seeker["entry_mismatch_ids"], "junior demo ads asking for 2+ years should show"
    assert seeker["red_flag_ids"]
    postings = json.loads((tmp_path / "out" / "postings.json").read_text())
    relevant = {p["id"] for p in postings}
    assert set(seeker["red_flag_ids"]) <= relevant
    markdown = (tmp_path / "out" / "brief.md").read_text()
    assert "## Ad quality checks" in markdown
