"""Prompts live in markdown files next to this module, one per task, with a version line."""

from __future__ import annotations

from functools import cache
from importlib import resources


@cache
def load(name: str) -> str:
    text = resources.files(__package__).joinpath(f"{name}.md").read_text(encoding="utf-8")
    lines = text.splitlines()
    if lines and lines[0].startswith("<!-- version"):
        lines = lines[1:]
    return "\n".join(lines).strip()
