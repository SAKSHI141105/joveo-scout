"""FastAPI app: start a run, stream its progress, answer its questions, read the brief.

    uv run uvicorn --factory scout.api.app:app_factory --reload

Runs stream as server-sent events over POST, so the UI reads them with fetch. One run per
thread may stream at a time: a second resume while one is streaming gets 409.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator, Callable
from contextlib import AsyncExitStack, asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse, StreamingResponse
from langchain_core.runnables import RunnableConfig
from langgraph.store.base import BaseStore
from langgraph.types import Command
from pydantic import BaseModel, Field

from scout.api.sse import encode, run_events, with_heartbeat
from scout.config import ConfigError, Settings, get_settings
from scout.domain.models import SUPPORTED_CURRENCIES
from scout.graph.builder import ScoutGraph, build_graph, open_checkpointer, open_store
from scout.graph.deps import ScoutContext, build_context
from scout.graph.memory import USER_ID, load_prefs, remembers, save_prefs

ContextFactory = Callable[[Settings], ScoutContext]
MAX_EVIDENCE = 200


class StartRun(BaseModel):
    request: str = Field(min_length=1, max_length=500)
    user_id: str | None = Field(default=None, max_length=100)
    require_plan_approval: bool | None = None


class Preferences(BaseModel):
    currency: str | None = Field(default=None, max_length=3)


class ResumeRun(BaseModel):
    # Answers to the pending question. Leave out to retry a run that failed part way.
    resume: dict[str, Any] | None = None
    interrupt_id: str | None = None


class Runs:
    """Shared app state: the compiled graph and which threads are streaming right now."""

    def __init__(
        self,
        graph: ScoutGraph,
        settings: Settings,
        factory: ContextFactory,
        store: BaseStore | None = None,
    ) -> None:
        self.graph = graph
        self.store = store
        self.settings = settings
        self.factory = factory
        self.active: set[str] = set()

    def config(self, thread_id: str) -> RunnableConfig:
        return {
            "configurable": {"thread_id": thread_id},
            "max_concurrency": self.settings.llm_max_concurrency,
        }


def create_app(
    settings: Settings | None = None,
    context_factory: ContextFactory = build_context,
    graph: ScoutGraph | None = None,
    store: BaseStore | None = None,
) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with AsyncExitStack() as stack:
            memory = store
            compiled = graph
            if compiled is None:
                saver = await stack.enter_async_context(open_checkpointer(settings))
                if memory is None:
                    memory = await stack.enter_async_context(open_store(settings))
                compiled = build_graph(checkpointer=saver, store=memory)
            app.state.runs = Runs(compiled, settings, context_factory, memory)
            yield

    app = FastAPI(title="Talent Market Scout", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[o.strip() for o in settings.api_cors_origins.split(",") if o.strip()],
        allow_methods=["GET", "POST", "PUT"],
        allow_headers=["content-type"],
    )

    def runs(request: Request) -> Runs:
        return request.app.state.runs  # type: ignore[no-any-return]

    def stream(r: Runs, thread_id: str, payload: Any, started: bool) -> StreamingResponse:
        try:
            ctx = r.factory(r.settings)
        except ConfigError as exc:
            raise HTTPException(status_code=503, detail=f"Setup problem: {exc}") from exc
        r.active.add(thread_id)

        async def body() -> AsyncIterator[str]:
            try:
                if started:
                    yield encode("run_started", {"thread_id": thread_id})
                async for chunk in with_heartbeat(
                    run_events(r.graph, payload, r.config(thread_id), ctx)
                ):
                    yield chunk
            finally:
                r.active.discard(thread_id)

        return StreamingResponse(
            body(),
            media_type="text/event-stream",
            headers={"cache-control": "no-cache, no-transform", "x-accel-buffering": "no"},
        )

    async def snapshot_or_404(r: Runs, thread_id: str) -> Any:
        snapshot = await r.graph.aget_state(r.config(thread_id))
        if not snapshot.values:
            raise HTTPException(status_code=404, detail="No run with that id.")
        return snapshot

    @app.get("/api/health")
    async def health() -> dict[str, bool]:
        return {"ok": True, "demo": settings.demo_mode}

    @app.post("/api/runs")
    async def start_run(body: StartRun, request: Request) -> StreamingResponse:
        r = runs(request)
        if not body.request.strip():
            raise HTTPException(status_code=422, detail="The request is empty.")
        thread_id = uuid.uuid4().hex[:12]
        payload: dict[str, Any] = {"raw_request": body.request.strip()}
        if body.user_id:
            if not USER_ID.match(body.user_id):
                raise HTTPException(status_code=422, detail="Use letters, digits, dot, dash or _.")
            payload["user_id"] = body.user_id
        if body.require_plan_approval is not None:
            payload["require_plan_approval"] = body.require_plan_approval
        return stream(r, thread_id, payload, started=True)

    @app.post("/api/runs/{thread_id}/resume")
    async def resume_run(thread_id: str, body: ResumeRun, request: Request) -> StreamingResponse:
        r = runs(request)
        if thread_id in r.active:
            raise HTTPException(status_code=409, detail="This run is already moving.")
        snapshot = await snapshot_or_404(r, thread_id)
        if not snapshot.interrupts:
            if snapshot.next and body.resume is None:
                # Failed part way: carry on from the last saved step.
                return stream(r, thread_id, None, started=False)
            raise HTTPException(status_code=409, detail="This run is not waiting for an answer.")
        pending = snapshot.interrupts[0]
        if body.interrupt_id and body.interrupt_id != pending.id:
            raise HTTPException(status_code=409, detail="That question was already answered.")
        if body.resume is None:
            raise HTTPException(status_code=422, detail="Send the answers in resume.")
        return stream(r, thread_id, Command(resume=body.resume), started=False)

    @app.get("/api/runs/{thread_id}")
    async def run_status(thread_id: str, request: Request) -> dict[str, Any]:
        r = runs(request)
        snapshot = await snapshot_or_404(r, thread_id)
        values = snapshot.values
        brief = values.get("brief")
        if thread_id in r.active:
            status = "running"
        elif snapshot.interrupts:
            status = "paused"
        elif snapshot.next:
            status = "failed"
        elif values.get("stop_reason"):
            status = "stopped"
        else:
            status = "done"
        pending = snapshot.interrupts[0] if snapshot.interrupts else None
        return {
            "thread_id": thread_id,
            "status": status,
            "request": values.get("raw_request"),
            "interrupt": {"id": pending.id, "value": pending.value} if pending else None,
            "brief": brief.model_dump(mode="json") if brief else None,
            "markdown": values.get("brief_markdown"),
        }

    @app.get("/api/runs/{thread_id}/brief", response_model=None)
    async def get_brief(
        thread_id: str, request: Request, format: str = "json"
    ) -> dict[str, Any] | PlainTextResponse:
        snapshot = await snapshot_or_404(runs(request), thread_id)
        values = snapshot.values
        if format == "md":
            markdown = values.get("brief_markdown")
            if not markdown:
                raise HTTPException(status_code=404, detail="No brief yet.")
            return PlainTextResponse(markdown, media_type="text/markdown")
        brief = values.get("brief")
        if brief is None:
            raise HTTPException(status_code=404, detail="No brief yet.")
        return brief.model_dump(mode="json")  # type: ignore[no-any-return]

    @app.get("/api/runs/{thread_id}/postings")
    async def get_postings(thread_id: str, request: Request, ids: str = "") -> list[dict[str, Any]]:
        snapshot = await snapshot_or_404(runs(request), thread_id)
        wanted = [i for i in ids.split(",") if i][:MAX_EVIDENCE]
        by_id = {p.id: p for p in snapshot.values.get("deduped_postings") or []}
        return [by_id[i].model_dump(mode="json") for i in wanted if i in by_id]

    def user_or_400(user_id: str) -> str:
        if not remembers(user_id):
            raise HTTPException(
                status_code=400,
                detail="Use a user id of letters, digits, dot, dash or _ (not anonymous).",
            )
        return user_id

    @app.get("/api/users/{user_id}/preferences")
    async def get_preferences(user_id: str, request: Request) -> dict[str, Any]:
        prefs = await load_prefs(runs(request).store, user_or_400(user_id))
        return {"currency": prefs.get("currency")}

    @app.put("/api/users/{user_id}/preferences")
    async def put_preferences(user_id: str, body: Preferences, request: Request) -> dict[str, Any]:
        code = (body.currency or "").strip().upper() or None
        if code is not None and code not in SUPPORTED_CURRENCIES:
            supported = ", ".join(sorted(SUPPORTED_CURRENCIES))
            raise HTTPException(status_code=422, detail=f"Choose one of: {supported}.")
        r = runs(request)
        if r.store is None:
            raise HTTPException(status_code=503, detail="Preferences are not available here.")
        await save_prefs(r.store, user_or_400(user_id), {"currency": code})
        return {"currency": code}

    return app


def app_factory() -> FastAPI:
    """Entry point for uvicorn: `uvicorn --factory scout.api.app:app_factory`."""
    return create_app()
