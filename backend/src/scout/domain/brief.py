"""The market brief: the agent's final, structured output.

Two layers on purpose:
- `BriefNarrative` is what the LLM produces. It holds words and {placeholders}, never digits.
- `MarketBrief` is assembled by code from computed stats plus the filled-in narrative.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from scout.domain.analysis import CountItem, SeekerStats
from scout.domain.models import QAPair

Confidence = Literal["High", "Medium", "Low"]
OutlookLabel = Literal["Favourable", "Competitive", "Hard to fill"]
Dimension = Literal["demand", "compensation", "skills"]


class InsightText(BaseModel):
    insight_id: str = Field(description="Copy the id of the insight you are writing.")
    finding: str = Field(description="One sentence. Numbers only as {placeholders}.")


class BriefNarrative(BaseModel):
    """LLM output schema. Text fields may only use the placeholders it is given."""

    summary: str = Field(description="2 to 3 sentences. Numbers only as {placeholders}.")
    insights: list[InsightText]
    recommended_title: str = Field(description="Exactly one of the candidate titles given.")
    outlook_reason: str = Field(description="One line, under 160 characters, no digits.")


class Insight(BaseModel):
    id: str
    dimension: Dimension
    finding: str
    confidence: Confidence
    postings_count: int
    evidence_ids: list[str] = Field(default_factory=list)


class SalaryBand(BaseModel):
    low: float
    high: float
    currency: str
    period: str = "year"
    basis: str = "middle 50% of disclosed salaries, from the 25th to the 75th percentile"


class Recommendations(BaseModel):
    job_title: str
    salary_band: SalaryBand | None
    salary_band_note: str | None = None
    top_skills: list[str]


class HiringOutlook(BaseModel):
    label: OutlookLabel
    reason: str
    confidence: Confidence
    signals: dict[str, float | int | None] = Field(default_factory=dict)


class KeyFigure(BaseModel):
    """A headline number for the UI's stat tiles. Computed and formatted by code."""

    id: str
    label: str
    value: str
    confidence: Confidence
    evidence_ids: list[str] = Field(default_factory=list)


class RunNotes(BaseModel):
    questions_and_answers: list[QAPair] = Field(default_factory=list)
    postings_fetched: int = 0
    postings_unique: int = 0
    postings_relevant: int = 0
    postings_analysed: int = 0
    searches: list[str] = Field(default_factory=list)
    broaden_attempts: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    issues: list[str] = Field(default_factory=list)


class SalaryChart(BaseModel):
    """The spread of disclosed yearly pay, for the salary chart. Computed by code."""

    currency: str
    period: str = "year"
    minimum: float
    p25: float
    median: float
    p75: float
    maximum: float
    n_disclosed: int
    evidence_ids: list[str] = Field(default_factory=list)


class FreshnessChart(BaseModel):
    n_dated: int
    share_7d: float
    share_30d: float
    stale_share: float
    median_age_days: float | None = None


class SeekerChart(BaseModel):
    """Job-seeker checks for students and freshers, plus how open the ads are about pay."""

    stats: SeekerStats
    pay_disclosed_share: float = 0.0
    n_pay_disclosed: int = 0
    n_pay_predicted: int = 0
    n_pay_missing: int = 0


class BriefCharts(BaseModel):
    """Chart data for the web app, straight from the computed stats. No model involved."""

    skills: list[CountItem] = Field(default_factory=list)
    seniority: list[CountItem] = Field(default_factory=list)
    work_mode: list[CountItem] = Field(default_factory=list)
    employers: list[CountItem] = Field(default_factory=list)
    salary: SalaryChart | None = None
    freshness: FreshnessChart | None = None
    seeker: SeekerChart | None = None


class MarketBrief(BaseModel):
    role: str
    location: str
    generated_at: datetime
    summary: str
    insights: list[Insight]
    recommendations: Recommendations
    hiring_outlook: HiringOutlook
    run_notes: RunNotes
    figures: list[KeyFigure] = Field(default_factory=list)
    charts: BriefCharts = Field(default_factory=BriefCharts)
    demo: bool = False  # made-up postings from demo mode, never real data
