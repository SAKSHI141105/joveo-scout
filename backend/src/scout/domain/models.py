"""Domain values that flow through the graph.

Pure Pydantic, no vendor imports: adapters translate vendor data into these types,
so the agent never depends on Adzuna's or any LLM's shapes directly.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

Seniority = Literal["intern", "junior", "mid", "senior", "lead", "any"]
WorkMode = Literal["onsite", "remote", "hybrid", "any"]
SalaryPeriod = Literal["hour", "day", "week", "month", "year"]

# Countries the Adzuna search API covers, with the currency its salaries come in.
ADZUNA_COUNTRIES: dict[str, str] = {
    "at": "EUR",
    "au": "AUD",
    "be": "EUR",
    "br": "BRL",
    "ca": "CAD",
    "ch": "CHF",
    "de": "EUR",
    "es": "EUR",
    "fr": "EUR",
    "gb": "GBP",
    "in": "INR",
    "it": "EUR",
    "mx": "MXN",
    "nl": "EUR",
    "nz": "NZD",
    "pl": "PLN",
    "sg": "SGD",
    "us": "USD",
    "za": "ZAR",
}


COUNTRY_NAMES: dict[str, str] = {
    "at": "Austria",
    "au": "Australia",
    "be": "Belgium",
    "br": "Brazil",
    "ca": "Canada",
    "ch": "Switzerland",
    "de": "Germany",
    "es": "Spain",
    "fr": "France",
    "gb": "the United Kingdom",
    "in": "India",
    "it": "Italy",
    "mx": "Mexico",
    "nl": "the Netherlands",
    "nz": "New Zealand",
    "pl": "Poland",
    "sg": "Singapore",
    "us": "the United States",
    "za": "South Africa",
}


# Currencies with a daily European Central Bank reference rate (what Frankfurter serves).
# Every Adzuna country's currency is in this set.
SUPPORTED_CURRENCIES = frozenset(
    {
        "AUD", "BGN", "BRL", "CAD", "CHF", "CNY", "CZK", "DKK", "EUR", "GBP", "HKD",
        "HUF", "IDR", "ILS", "INR", "ISK", "JPY", "KRW", "MXN", "MYR", "NOK", "NZD",
        "PHP", "PLN", "RON", "SEK", "SGD", "THB", "TRY", "USD", "ZAR",
    }
)  # fmt: skip


class ParsedRequest(BaseModel):
    """The hiring request as structured fields."""

    role: str = Field(description="Job role as the user means it, e.g. 'Data Analyst'.")
    location: str = Field(description="City, region or country as the user wrote it.")
    country_code: str | None = Field(
        default=None, description="Two-letter lowercase country code, e.g. 'in', 'us'."
    )
    seniority: Seniority | None = None
    work_mode: WorkMode | None = None
    currency: str | None = Field(default=None, description="ISO 4217 code if the user named one.")

    @property
    def is_supported_country(self) -> bool:
        return (self.country_code or "").lower() in ADZUNA_COUNTRIES


class ClarifyingQuestion(BaseModel):
    id: str = Field(description="Short id such as 'q1'.")
    text: str = Field(description="One targeted question.")
    options: list[str] = Field(default_factory=list, description="2 to 5 suggested answers.")


class QAPair(BaseModel):
    question: str
    answer: str


class SearchPlan(BaseModel):
    """What to search for. Edited by the user (plan approval) or by broaden_search."""

    title_variants: list[str] = Field(min_length=1, max_length=8)
    location: str
    country_code: str
    max_days_old: int = Field(default=60, ge=1, le=120)
    target_postings: int = Field(default=150, ge=10, le=600)

    def describe(self) -> str:
        titles = ", ".join(self.title_variants)
        return (
            f"titles [{titles}] in {self.location} ({self.country_code}), "
            f"last {self.max_days_old} days, target {self.target_postings} postings"
        )


class Posting(BaseModel):
    """One job posting, normalized from any provider."""

    id: str  # provider-prefixed, e.g. "adzuna:4512345678"
    title: str
    company: str | None = None
    location: str = ""
    created_at: datetime | None = None
    url: str = ""
    snippet: str = ""
    salary_min: float | None = None
    salary_max: float | None = None
    salary_is_predicted: bool = False
    currency: str = ""
    contract_time: str | None = None
    contract_type: str | None = None
    query: str = ""  # which search produced it, for traceability


class JobQuery(BaseModel):
    what: str
    where: str
    country: str
    page: int = 1
    max_days_old: int = 30
    results_per_page: int = 50


class JobPage(BaseModel):
    postings: list[Posting]
    total_available: int | None = None
