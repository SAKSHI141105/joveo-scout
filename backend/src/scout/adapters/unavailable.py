"""Placeholder jobs provider used until the Adzuna adapter is wired in."""

from __future__ import annotations

from scout.domain.models import JobPage, JobQuery
from scout.ports.jobs import JobsProviderError


class UnavailableJobs:
    name = "unavailable"

    def supports_country(self, country: str) -> bool:
        return False

    async def search(self, query: JobQuery) -> JobPage:
        raise JobsProviderError("bad_request", "no jobs provider is configured")
