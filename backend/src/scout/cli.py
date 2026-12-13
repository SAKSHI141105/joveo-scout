"""Command line entry point.

    uv run python -m scout parse "Engineer, Texas"
    uv run python -m scout run "Data Analyst, Bangalore"
    uv run python -m scout run "Engineer, Texas" --until clarity_check
    uv run python -m scout run "Nurse, Leeds" --approve-plan
    uv run python -m scout resume <thread_id>

`run` and `resume` use the SQLite checkpointer by default, so you can stop the process at a
question and pick the run up later with `resume`.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

from langchain_core.runnables import RunnableConfig
from langgraph.types import Command

from scout.config import ConfigError, Settings, get_settings
from scout.graph.builder import ScoutGraph, build_graph, open_checkpointer, open_store
from scout.graph.deps import ScoutContext, build_context
from scout.logging import bind_run, configure_logging

Ask = Callable[[str], str]


def ask_questions(payload: dict[str, Any], ask: Ask = input) -> dict[str, str]:
    """Show one round of questions; a number picks an option, anything else is free text."""
    print(f"\nA few questions first (round {payload.get('round', 1)}):")
    answers: dict[str, str] = {}
    for q in payload.get("questions", []):
        print(f"\n{q['text']}")
        options = q.get("options") or []
        for i, option in enumerate(options, start=1):
            print(f"  {i}. {option}")
        reply = ask("> ").strip()
        if reply.isdigit() and 1 <= int(reply) <= len(options):
            reply = options[int(reply) - 1]
        answers[q["id"]] = reply
    return answers


def ask_plan(payload: dict[str, Any], ask: Ask = input) -> dict[str, Any]:
    """Show the search plan; Enter approves, "e" edits titles, place and dates, "c" cancels."""
    plan = payload.get("plan") or {}
    if payload.get("problem"):
        print(f"\n{payload['problem']}")
    print("\nSearch plan:")
    print(f"  titles:   {', '.join(plan.get('title_variants', []))}")
    print(f"  location: {plan.get('location') or 'whole country'} ({plan.get('country_code')})")
    print(f"  posted:   last {plan.get('max_days_old')} days")
    print(f"  target:   {plan.get('target_postings')} postings")
    reply = ask("Approve? [Enter = yes, e = edit, c = cancel] > ").strip().lower()
    if reply in {"c", "cancel", "n", "no"}:
        return {"decision": "cancel"}
    if reply not in {"e", "edit"}:
        return {"decision": "approve"}
    edit: dict[str, Any] = {}
    titles = ask("Titles, comma separated (Enter keeps them) > ").strip()
    if titles:
        edit["title_variants"] = [t.strip() for t in titles.split(",")]
    location = ask("Location (Enter keeps it) > ").strip()
    if location:
        edit["location"] = location
    days = ask("Days back, 1 to 120 (Enter keeps it) > ").strip()
    if days:
        edit["max_days_old"] = int(days) if days.isdigit() else days
    return {"decision": "edit", "plan": edit}


def answer_interrupt(payload: dict[str, Any], ask: Ask = input) -> Any:
    if payload.get("type") == "plan":
        return ask_plan(payload, ask)
    return {"answers": ask_questions(payload, ask)}


async def drive(
    graph: ScoutGraph,
    first_input: Any,
    config: RunnableConfig,
    ctx: ScoutContext,
    ask: Ask = input,
    show: Callable[[str], None] = print,
) -> dict[str, Any]:
    """Stream the run, answering interrupts until it finishes or stops at --until."""
    payload: Any = first_input
    while True:
        async for chunk in graph.astream(payload, config, context=ctx, stream_mode="updates"):
            for node in chunk:
                if node != "__interrupt__":
                    show(f"  done: {node}")
        snapshot = await graph.aget_state(config)
        if snapshot.interrupts:
            payload = Command(resume=answer_interrupt(snapshot.interrupts[0].value, ask))
            continue
        return dict(snapshot.values) | {"__next__": list(snapshot.next)}


def write_outputs(values: dict[str, Any], folder: Path) -> list[Path]:
    """Save a finished run: brief.json, brief.md, questions.json and the evidence postings."""
    if values.get("__next__") or not values.get("brief_markdown"):
        return []
    folder.mkdir(parents=True, exist_ok=True)
    written = []

    def save(name: str, text: str) -> None:
        path = folder / name
        path.write_text(text, encoding="utf-8")
        written.append(path)

    save("brief.md", str(values["brief_markdown"]))
    if brief := values.get("brief"):
        save("brief.json", brief.model_dump_json(indent=2))
    qa = [pair.model_dump() for pair in values.get("clarification_answers") or []]
    save(
        "questions.json",
        json.dumps({"request": values.get("raw_request"), "questions_and_answers": qa}, indent=2),
    )
    stats = values.get("stats")
    relevant = set(stats.relevant_ids) if stats else set()
    evidence = [
        p.model_dump(mode="json") for p in values.get("deduped_postings") or [] if p.id in relevant
    ]
    save("postings.json", json.dumps(evidence, indent=2, ensure_ascii=False))
    return written


def summarise(values: dict[str, Any]) -> str:
    if values.get("stop_reason"):
        return f"\nStopped: {values['stop_reason']}"
    if values.get("brief_markdown"):
        return "\n" + str(values["brief_markdown"])
    lines = []
    if parsed := values.get("parsed_request"):
        lines.append(f"Request: {parsed.model_dump_json(exclude_none=True)}")
    for qa in values.get("clarification_answers") or []:
        lines.append(f"Q: {qa.question} A: {qa.answer}")
    for a in values.get("assumptions") or []:
        lines.append(f"Assumption: {a}")
    if plan := values.get("search_plan"):
        lines.append(f"Plan: {plan.describe()}")
    if values.get("postings"):
        lines.append(f"Postings fetched: {len(values['postings'])}")
    if values.get("__next__"):
        lines.append(f"Paused before: {', '.join(values['__next__'])}")
    return "\n" + "\n".join(lines)


async def _run(
    settings: Settings,
    request: str | None,
    thread_id: str,
    until: str | None,
    approve_plan: bool = False,
    user_id: str | None = None,
) -> dict[str, Any]:
    ctx = build_context(settings)
    config: RunnableConfig = {
        "configurable": {"thread_id": thread_id},
        "max_concurrency": settings.llm_max_concurrency,
    }
    async with open_checkpointer(settings) as saver, open_store(settings) as store:
        graph = build_graph(
            checkpointer=saver, store=store, interrupt_after=[until] if until else None
        )
        if request is None:
            snapshot = await graph.aget_state(config)
            if not snapshot.next:
                raise SystemExit(f"Nothing to resume for thread {thread_id}.")
            first: Any = None
            if snapshot.interrupts:
                first = Command(resume=answer_interrupt(snapshot.interrupts[0].value))
        else:
            first = {"raw_request": request}
            if approve_plan:
                first["require_plan_approval"] = True
            if user_id:
                first["user_id"] = user_id
        with bind_run(uuid.uuid4().hex[:8], thread_id):
            return await drive(graph, first, config, ctx)


async def _fetch(settings: Settings, what: str, where: str, country: str) -> int:
    from scout.adapters.adzuna import AdzunaJobs
    from scout.domain.models import JobQuery
    from scout.ports.jobs import JobsProviderError

    settings.require_adzuna()
    jobs = AdzunaJobs(
        settings.adzuna_app_id,
        settings.adzuna_app_key.get_secret_value(),
        timeout=settings.adzuna_timeout_seconds,
        max_calls=1,
    )
    try:
        page = await jobs.search(JobQuery(what=what, where=where, country=country))
    except JobsProviderError as exc:
        print(f"Search failed ({exc.kind}): {exc}", file=sys.stderr)
        return 1
    print(f"Adzuna reports {page.total_available} matching postings; got {len(page.postings)}.")
    for posting in page.postings[:3]:
        print(
            f"  - {posting.title} | {posting.company or 'company not given'} | {posting.location}"
        )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="scout", description="Talent Market Scout")
    parser.add_argument(
        "--demo",
        action="store_true",
        help="try it with made-up postings and no API keys (never real data)",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    p_parse = sub.add_parser("parse", help="parse and judge a request, no search")
    p_parse.add_argument("request")
    p_run = sub.add_parser("run", help="run the agent on a request")
    p_run.add_argument("request")
    p_run.add_argument("--thread", default=None, help="thread id (default: random)")
    p_run.add_argument("--until", default=None, help="stop after this node")
    p_run.add_argument("--out", default=None, help="folder for the outputs (default: out/<thread>)")
    p_run.add_argument(
        "--user", default=None, help="your user id, so a currency you name is remembered"
    )
    p_run.add_argument(
        "--approve-plan", action="store_true", help="show the search plan and wait for a yes"
    )
    p_resume = sub.add_parser("resume", help="resume a paused run")
    p_resume.add_argument("thread")
    p_resume.add_argument("--out", default=None, help="folder for the outputs")
    p_fetch = sub.add_parser("fetch", help="one raw jobs search, to check the Adzuna keys")
    p_fetch.add_argument("what")
    p_fetch.add_argument("where")
    p_fetch.add_argument("country", help="two-letter code, e.g. in, us, gb")
    args = parser.parse_args(argv)

    settings = get_settings()
    if args.demo:
        settings = settings.model_copy(update={"demo_mode": True})
    configure_logging(settings.log_level)
    out = getattr(args, "out", None)
    if settings.demo_mode and out and "samples" in Path(out).resolve().parts:
        print(
            "Demo runs can't be saved in samples/, because the samples must come from real "
            "runs. Drop --demo, or pick another --out folder.",
            file=sys.stderr,
        )
        return 2
    if settings.demo_mode:
        print("Demo mode: made-up postings, not real job market data.")
    try:
        if args.command == "fetch":
            return asyncio.run(_fetch(settings, args.what, args.where, args.country))
        if args.command == "parse":
            settings = settings.model_copy(update={"checkpointer": "memory"})
            values = asyncio.run(
                _run(settings, args.request, uuid.uuid4().hex[:8], "clarity_check")
            )
            out = {
                "parsed_request": values["parsed_request"].model_dump()
                if values.get("parsed_request")
                else None,
                "request_clear": values.get("request_clear"),
                "questions": [q.model_dump() for q in values.get("clarification_questions") or []],
                "assumptions": values.get("assumptions") or [],
                "stop_reason": values.get("stop_reason"),
            }
            print(json.dumps(out, indent=2, ensure_ascii=False))
            return 0
        thread_id = (
            args.thread if args.command == "resume" else (args.thread or uuid.uuid4().hex[:8])
        )
        if args.command == "run":
            print(f"thread: {thread_id}")
        request = args.request if args.command == "run" else None
        values = asyncio.run(
            _run(
                settings,
                request,
                thread_id,
                getattr(args, "until", None),
                getattr(args, "approve_plan", False),
                getattr(args, "user", None),
            )
        )
        print(summarise(values))
        folder = Path(args.out) if args.out else settings.output_dir / thread_id
        written = write_outputs(values, folder)
        if written:
            print(f"Saved to {written[0].parent}: {', '.join(p.name for p in written)}")
        return 0
    except ConfigError as exc:
        print(f"Setup problem: {exc}", file=sys.stderr)
        return 2
    except (KeyboardInterrupt, EOFError):
        print("\nPaused. Resume later with: python -m scout resume <thread_id>", file=sys.stderr)
        return 130
