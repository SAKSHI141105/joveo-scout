"""JSON logging with run_id and thread_id on every line.

Why contextvars: the API serves many runs at once, and asyncio tasks each keep their own
copy, so a log line always carries the ids of the run that produced it.
"""

from __future__ import annotations

import contextlib
import json
import logging
import re
from collections.abc import Iterator
from contextvars import ContextVar
from datetime import UTC, datetime

run_id_var: ContextVar[str] = ContextVar("run_id", default="-")
thread_id_var: ContextVar[str] = ContextVar("thread_id", default="-")

# Adzuna puts its key in the query string; httpx logs full URLs. Mask any key-like param.
_SECRET_PARAM = re.compile(r"(app_key|app_id|api_key|key)=([^&\s\"']+)", re.IGNORECASE)


def redact(text: str) -> str:
    return _SECRET_PARAM.sub(r"\1=***", text)


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "run_id": run_id_var.get(),
            "thread_id": thread_id_var.get(),
            "msg": redact(record.getMessage()),
        }
        extra = getattr(record, "data", None)
        if isinstance(extra, dict):
            payload["data"] = extra
        if record.exc_info:
            payload["exc"] = redact(self.formatException(record.exc_info))
        return json.dumps(payload, default=str, ensure_ascii=False)


def configure_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level.upper())
    # httpx logs every request URL at INFO; keep it quiet, and redaction covers the rest.
    for noisy in ("httpx", "httpcore"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


@contextlib.contextmanager
def bind_run(run_id: str, thread_id: str) -> Iterator[None]:
    """Attach ids to every log line written inside the block."""
    run_token = run_id_var.set(run_id)
    thread_token = thread_id_var.set(thread_id)
    try:
        yield
    finally:
        run_id_var.reset(run_token)
        thread_id_var.reset(thread_token)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
