"""Run the agent on every request in tests/smoke/requests.txt and report how each run ended.

Live APIs: needs ADZUNA_APP_ID, ADZUNA_APP_KEY and an LLM key in .env. Questions are answered
automatically with the first option, so the run needs no typing.

    uv run python scripts/smoke.py                 # all requests
    uv run python scripts/smoke.py --limit 5       # the first five
    uv run python scripts/smoke.py --max-calls 6   # Adzuna searches per run (default 6)

Each finished run is saved under out/smoke/<n>/. The exit code is 1 if any run crashed.
"""

from __future__ import annotations

import argparse
import asyncio
import time
import traceback
from pathlib import Path
from typing import Any

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.memory import InMemorySaver

from scout.cli import drive, write_outputs
from scout.config import ConfigError, get_settings
from scout.graph.builder import build_graph, make_serde
from scout.graph.deps import build_context
from scout.logging import configure_logging

REQUESTS = Path(__file__).resolve().parent.parent / "tests" / "smoke" / "requests.txt"


def first_option(_prompt: str) -> str:
    return "1"


def load_requests(path: Path) -> list[str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [line for line in lines if line.strip() and not line.lstrip().startswith("#")]


def outcome(values: dict[str, Any]) -> str:
    if values.get("stop_reason"):
        return f"stopped: {values['stop_reason'][:70]}"
    brief = values.get("brief")
    if brief is None:
        return "no brief"
    return (
        f"brief: {brief.run_notes.postings_relevant} relevant, "
        f"outlook {brief.hiring_outlook.label} ({brief.hiring_outlook.confidence}), "
        f"{len(values.get('clarification_answers') or [])} answers"
    )


async def main(limit: int | None, max_calls: int) -> int:
    settings = get_settings().model_copy(
        update={"checkpointer": "memory", "adzuna_max_calls_per_run": max_calls}
    )
    configure_logging("WARNING")
    try:
        ctx = build_context(settings)
    except ConfigError as exc:
        print(f"Setup problem: {exc}")
        return 2
    requests = load_requests(REQUESTS)[:limit]
    crashed = 0
    for n, request in enumerate(requests, start=1):
        graph = build_graph(checkpointer=InMemorySaver(serde=make_serde()))
        config: RunnableConfig = {
            "configurable": {"thread_id": f"smoke-{n}"},
            "max_concurrency": settings.llm_max_concurrency,
        }
        started = time.monotonic()
        try:
            values = await drive(
                graph, {"raw_request": request}, config, ctx, ask=first_option, show=lambda _: None
            )
            write_outputs(values, settings.output_dir / "smoke" / str(n))
            result = outcome(values)
        except Exception:  # report every crash and carry on with the next request
            crashed += 1
            result = "CRASH\n" + traceback.format_exc(limit=3)
        print(f"{n:>2}. {request!r:<70} {time.monotonic() - started:5.1f}s  {result}")
    print(f"\n{len(requests) - crashed} completed, {crashed} crashed.")
    return 1 if crashed else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--max-calls", type=int, default=6)
    args = parser.parse_args()
    raise SystemExit(asyncio.run(main(args.limit, args.max_calls)))
