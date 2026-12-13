"""The HTTP API over the real graph, with scripted models and no network."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import httpx
from fastapi import FastAPI
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore

from scout.api.app import create_app
from scout.api.sse import with_heartbeat
from scout.config import ConfigError, Settings
from scout.graph.builder import build_graph, make_serde
from scout.graph.deps import ScoutContext
from tests.fakes.context import ScriptedModels, context_with, fake_settings, plan_for

ENG_TX = {"role": "Engineer", "location": "Texas", "country_code": "us"}
SWE_AUSTIN = {"role": "Software Engineer", "location": "Austin, Texas", "country_code": "us"}
UNCLEAR = {
    "clear": False,
    "questions": [{"id": "a", "text": "Which kind of engineer?", "options": ["Software"]}],
    "refined": ENG_TX,
}
ANSWERS = {"r1q1": "Software"}


def parse(body: str) -> list[tuple[str, Any]]:
    events = []
    for block in body.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        events.append((lines["event"], json.loads(lines["data"])))
    return events


def engineer_texas() -> ScriptedModels:
    return ScriptedModels(
        {
            "intake": [ENG_TX],
            "clarity": [UNCLEAR, {"clear": True, "refined": SWE_AUSTIN}],
            "plan": [plan_for(SWE_AUSTIN)],
        }
    )


@asynccontextmanager
async def client_for(
    models: ScriptedModels, factory: Any = None
) -> AsyncIterator[tuple[httpx.AsyncClient, FastAPI]]:
    ctx = context_with(models)
    app = create_app(
        settings=fake_settings(),
        context_factory=factory or (lambda _settings: ctx),
        graph=build_graph(checkpointer=InMemorySaver(serde=make_serde())),
    )
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            yield client, app


async def start(client: httpx.AsyncClient, request: str) -> list[tuple[str, Any]]:
    response = await client.post("/api/runs", json={"request": request})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    return parse(response.text)


async def test_health() -> None:
    async with client_for(engineer_texas()) as (client, _):
        assert (await client.get("/api/health")).json() == {"ok": True, "demo": False}


async def test_start_pauses_with_questions_then_resume_finishes() -> None:
    async with client_for(engineer_texas()) as (client, _):
        events = await start(client, "Engineer, Texas")
        names = [name for name, _ in events]
        assert names[0] == "run_started"
        assert "node_finished" in names
        assert names[-1] == "interrupt"
        thread_id = events[0][1]["thread_id"]
        pending = events[-1][1]
        assert pending["value"]["type"] == "clarify"
        assert pending["value"]["questions"][0]["id"] == "r1q1"

        status = (await client.get(f"/api/runs/{thread_id}")).json()
        assert status["status"] == "paused"
        assert status["interrupt"]["id"] == pending["id"]
        assert status["request"] == "Engineer, Texas"

        resumed = await client.post(
            f"/api/runs/{thread_id}/resume",
            json={"resume": ANSWERS, "interrupt_id": pending["id"]},
        )
        assert resumed.status_code == 200
        tail = parse(resumed.text)
        assert tail[0][0] == "node_finished"
        assert tail[-1][0] == "done"
        assert tail[-1][1]["status"] in {"done", "stopped"}

        status = (await client.get(f"/api/runs/{thread_id}")).json()
        assert status["status"] in {"done", "stopped"}
        assert status["interrupt"] is None


async def test_resume_twice_is_refused() -> None:
    async with client_for(engineer_texas()) as (client, _):
        events = await start(client, "Engineer, Texas")
        thread_id = events[0][1]["thread_id"]
        first = await client.post(f"/api/runs/{thread_id}/resume", json={"resume": ANSWERS})
        assert first.status_code == 200
        second = await client.post(f"/api/runs/{thread_id}/resume", json={"resume": ANSWERS})
        assert second.status_code == 409
        assert "not waiting" in second.json()["detail"]


async def test_stale_interrupt_id_is_refused() -> None:
    async with client_for(engineer_texas()) as (client, _):
        events = await start(client, "Engineer, Texas")
        thread_id = events[0][1]["thread_id"]
        response = await client.post(
            f"/api/runs/{thread_id}/resume", json={"resume": ANSWERS, "interrupt_id": "old"}
        )
        assert response.status_code == 409


async def test_resume_while_streaming_is_refused() -> None:
    async with client_for(engineer_texas()) as (client, app):
        events = await start(client, "Engineer, Texas")
        thread_id = events[0][1]["thread_id"]
        app.state.runs.active.add(thread_id)
        response = await client.post(f"/api/runs/{thread_id}/resume", json={"resume": ANSWERS})
        assert response.status_code == 409
        assert (await client.get(f"/api/runs/{thread_id}")).json()["status"] == "running"


async def test_unknown_run_is_404() -> None:
    async with client_for(engineer_texas()) as (client, _):
        assert (await client.get("/api/runs/nope")).status_code == 404
        assert (await client.get("/api/runs/nope/brief")).status_code == 404
        response = await client.post("/api/runs/nope/resume", json={"resume": {}})
        assert response.status_code == 404


async def test_brief_is_404_while_paused() -> None:
    async with client_for(engineer_texas()) as (client, _):
        events = await start(client, "Engineer, Texas")
        thread_id = events[0][1]["thread_id"]
        assert (await client.get(f"/api/runs/{thread_id}/brief")).status_code == 404
        assert (await client.get(f"/api/runs/{thread_id}/brief?format=md")).status_code == 404
        assert (await client.get(f"/api/runs/{thread_id}/postings?ids=a,b")).json() == []


async def test_empty_request_is_rejected() -> None:
    async with client_for(engineer_texas()) as (client, _):
        assert (await client.post("/api/runs", json={"request": ""})).status_code == 422
        assert (await client.post("/api/runs", json={"request": "   "})).status_code == 422


async def test_missing_keys_is_a_setup_problem() -> None:
    def no_keys(_settings: Settings) -> ScoutContext:
        raise ConfigError("Missing ADZUNA_APP_ID. Add it to backend/.env.")

    async with client_for(engineer_texas(), factory=no_keys) as (client, _):
        response = await client.post("/api/runs", json={"request": "Data analyst, Bangalore"})
        assert response.status_code == 503
        assert "ADZUNA_APP_ID" in response.json()["detail"]


async def test_model_failure_becomes_an_error_event() -> None:
    models = ScriptedModels({"intake": [RuntimeError("model down")]})
    async with client_for(models) as (client, _):
        events = await start(client, "Data analyst, Bangalore")
        assert events[0][0] == "run_started"
        assert events[-1][0] == "error"
        assert "RuntimeError" in events[-1][1]["message"]


async def test_heartbeat_when_quiet() -> None:
    async def slow() -> AsyncIterator[tuple[str, Any]]:
        await asyncio.sleep(0.05)
        yield "done", {"status": "done"}

    chunks = [chunk async for chunk in with_heartbeat(slow(), every=0.01)]
    assert chunks[0].startswith("event: heartbeat")
    assert chunks[-1].startswith("event: done")


async def test_plan_approval_over_http() -> None:
    da_blr = {"role": "Data Analyst", "location": "Bangalore", "country_code": "in"}
    models = ScriptedModels(
        {
            "intake": [da_blr],
            "clarity": [{"clear": True, "refined": da_blr}],
            "plan": [plan_for(da_blr)],
        }
    )
    async with client_for(models) as (client, _):
        response = await client.post(
            "/api/runs", json={"request": "Data Analyst, Bangalore", "require_plan_approval": True}
        )
        events = parse(response.text)
        thread_id = events[0][1]["thread_id"]
        assert events[-1][0] == "interrupt"
        assert events[-1][1]["value"]["type"] == "plan"
        resumed = await client.post(
            f"/api/runs/{thread_id}/resume", json={"resume": {"decision": "cancel"}}
        )
        tail = parse(resumed.text)
        assert tail[0][1]["summary"] == "Stopped at the search plan."
        assert tail[-1] == ("done", tail[-1][1])
        assert tail[-1][1]["status"] == "stopped"


async def test_preferences_round_trip() -> None:
    store = InMemoryStore()
    ctx = context_with(engineer_texas())
    app = create_app(
        settings=fake_settings(),
        context_factory=lambda _s: ctx,
        graph=build_graph(checkpointer=InMemorySaver(serde=make_serde()), store=store),
        store=store,
    )
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            url = "/api/users/sakshi/preferences"
            assert (await client.get(url)).json() == {"currency": None}
            assert (await client.put(url, json={"currency": "usd"})).json() == {"currency": "USD"}
            assert (await client.get(url)).json() == {"currency": "USD"}
            assert (await client.put(url, json={"currency": "XYZ"})).status_code == 422
            assert (await client.put(url, json={"currency": None})).json() == {"currency": None}
            bad = await client.put("/api/users/anonymous/preferences", json={"currency": "USD"})
            assert bad.status_code == 400
            run = await client.post("/api/runs", json={"request": "x", "user_id": "a b"})
            assert run.status_code == 422


async def test_failed_run_can_be_retried_from_where_it_stopped() -> None:
    models = ScriptedModels(
        {
            "intake": [ENG_TX],
            "clarity": [UNCLEAR, {"clear": True, "refined": SWE_AUSTIN}],
            "plan": [RuntimeError("down"), plan_for(SWE_AUSTIN)],
        },
    )
    async with client_for(models) as (client, _):
        events = await start(client, "Engineer, Texas")
        thread_id = events[0][1]["thread_id"]
        failed = parse(
            (await client.post(f"/api/runs/{thread_id}/resume", json={"resume": ANSWERS})).text
        )
        assert failed[-1][0] == "error"
        assert (await client.get(f"/api/runs/{thread_id}")).json()["status"] == "failed"
        retried = parse((await client.post(f"/api/runs/{thread_id}/resume", json={})).text)
        assert retried[-1][0] == "done"


async def test_paused_run_needs_answers() -> None:
    async with client_for(engineer_texas()) as (client, _):
        events = await start(client, "Engineer, Texas")
        thread_id = events[0][1]["thread_id"]
        response = await client.post(f"/api/runs/{thread_id}/resume", json={})
        assert response.status_code == 422
