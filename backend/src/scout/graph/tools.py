"""The agent's tool. Stub until F1.6, when it calls the jobs provider."""

from __future__ import annotations

from langchain_core.tools import tool


@tool
def search_jobs(what: str, where: str) -> str:
    """Search job postings by title keywords and location."""
    return "search_jobs is not implemented yet"


TOOLS = [search_jobs]
