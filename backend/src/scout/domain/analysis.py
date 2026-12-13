"""Analysis values: what the LLM extracts per posting, and the numbers code computes."""

from __future__ import annotations

from pydantic import BaseModel, Field

from scout.domain.models import SalaryPeriod, Seniority, WorkMode


class PostingExtraction(BaseModel):
    """LLM output for one posting. Language work only: no counting."""

    posting_id: str = Field(description="The id attribute of the posting, copied exactly.")
    relevant: bool = Field(description="True if this posting is really for the requested role.")
    skills: list[str] = Field(
        default_factory=list,
        description="Skills, tools and technologies the posting asks for, as written. Max 15.",
    )
    seniority: Seniority | None = None
    work_mode: WorkMode | None = None
    salary_period: SalaryPeriod | None = Field(
        default=None,
        description="Only if the text states the pay period explicitly (per hour, per month).",
    )


class BatchExtraction(BaseModel):
    """Structured output schema for one batch."""

    items: list[PostingExtraction]


class BatchResult(BaseModel):
    """One batch's outcome, written by a parallel analyse_batch task."""

    batch_id: int
    posting_ids: list[str]
    items: list[PostingExtraction] = Field(default_factory=list)
    failed: bool = False
    error: str | None = None


class SkillMerge(BaseModel):
    """LLM output for merging spelling variants. Each group maps variants to one name."""

    groups: list[SkillGroup] = Field(default_factory=list)


class SkillGroup(BaseModel):
    canonical: str = Field(description="The best-known spelling, chosen from the variants.")
    variants: list[str] = Field(description="Spellings from the input list that mean the same.")


SkillMerge.model_rebuild()


class MergedAnalysis(BaseModel):
    relevant_ids: list[str] = Field(default_factory=list)
    analysed_ids: list[str] = Field(default_factory=list)
    unanalysed_ids: list[str] = Field(default_factory=list)
    skills_by_posting: dict[str, list[str]] = Field(default_factory=dict)
    seniority_by_posting: dict[str, str] = Field(default_factory=dict)
    work_mode_by_posting: dict[str, str] = Field(default_factory=dict)
    salary_period_by_posting: dict[str, str] = Field(default_factory=dict)


class CountItem(BaseModel):
    name: str
    count: int
    share: float
    evidence_ids: list[str] = Field(default_factory=list)


class SalaryStats(BaseModel):
    currency: str
    period: str = "year"
    n_relevant: int = 0
    n_disclosed: int = 0
    n_predicted_excluded: int = 0
    n_missing: int = 0
    n_outliers_excluded: int = 0
    n_period_guessed: int = 0
    disclosure_share: float = 0.0
    median: float | None = None
    p25: float | None = None
    p75: float | None = None
    minimum: float | None = None
    maximum: float | None = None
    conversions: dict[str, int] = Field(default_factory=dict)
    evidence_ids: list[str] = Field(default_factory=list)
    band_available: bool = False
    note: str | None = None
    # Set when figures were converted from the postings' currency.
    converted_from: str | None = None
    fx_rate: float | None = None
    fx_date: str | None = None
    fx_source: str | None = None


class RecencyStats(BaseModel):
    n_dated: int = 0
    median_age_days: float | None = None
    share_7d: float = 0.0
    share_30d: float = 0.0
    stale_share: float = 0.0
    fresh_ids: list[str] = Field(default_factory=list)
    stale_ids: list[str] = Field(default_factory=list)


class DemandStats(BaseModel):
    relevant_count: int = 0
    analysed_count: int = 0
    distinct_employers: int = 0
    top_employers: list[CountItem] = Field(default_factory=list)
    top3_share: float = 0.0
    fresh_volume: int = 0
    market_volume: int | None = None
    market_volume_query: str | None = None


class SeekerStats(BaseModel):
    """What a student or fresher should know before applying, read from the ad text by rules.

    Every list holds posting ids, so each count can be checked against the ads.
    """

    n_postings: int = 0
    n_years_stated: int = 0
    experience: list[CountItem] = Field(default_factory=list)
    fresher_ids: list[str] = Field(default_factory=list)
    fresher_share: float = 0.0
    entry_ids: list[str] = Field(default_factory=list)
    entry_mismatch_ids: list[str] = Field(default_factory=list)
    stale_ids: list[str] = Field(default_factory=list)
    red_flags: list[CountItem] = Field(default_factory=list)
    red_flag_ids: list[str] = Field(default_factory=list)


class MarketStats(BaseModel):
    """Every number in the brief comes from here."""

    relevant_ids: list[str] = Field(default_factory=list)
    demand: DemandStats = Field(default_factory=DemandStats)
    salary: SalaryStats
    recency: RecencyStats = Field(default_factory=RecencyStats)
    skills: list[CountItem] = Field(default_factory=list)
    titles: list[CountItem] = Field(default_factory=list)
    seniority_mix: list[CountItem] = Field(default_factory=list)
    work_mode_mix: list[CountItem] = Field(default_factory=list)
    seeker: SeekerStats = Field(default_factory=SeekerStats)
