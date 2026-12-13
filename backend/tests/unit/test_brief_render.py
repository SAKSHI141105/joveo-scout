"""Markdown rendering: all five sections, and honest wording when data is thin."""

from __future__ import annotations

from datetime import UTC, datetime

from scout.domain.brief import (
    HiringOutlook,
    Insight,
    MarketBrief,
    Recommendations,
    RunNotes,
    SalaryBand,
)
from scout.domain.models import QAPair
from scout.render.markdown import render_brief, render_stop

SECTIONS = ["## Summary", "## Insights", "## Recommendations", "## Hiring outlook", "## Run notes"]


def brief(band: SalaryBand | None, qa: list[QAPair] | None = None) -> MarketBrief:
    return MarketBrief(
        role="Software Engineer",
        location="Austin, Texas",
        generated_at=datetime(2026, 12, 13, 9, 30, tzinfo=UTC),
        summary="Austin has steady demand. Pay is broad.",
        insights=[
            Insight(
                id="demand_volume",
                dimension="demand",
                finding="Many employers hire.",
                confidence="High",
                postings_count=1,
                evidence_ids=["adzuna:1"],
            )
        ],
        recommendations=Recommendations(
            job_title="Software Engineer",
            salary_band=band,
            salary_band_note="Only 3 postings disclosed a salary, fewer than 5, so no band.",
            top_skills=["Python", "AWS"],
        ),
        hiring_outlook=HiringOutlook(
            label="Competitive", reason="Many employers want this profile.", confidence="Medium"
        ),
        run_notes=RunNotes(
            questions_and_answers=qa or [],
            postings_fetched=120,
            postings_unique=100,
            postings_relevant=80,
            postings_analysed=100,
            searches=["Software Engineer in Austin, Texas"],
            assumptions=["Software engineer means software, not civil."],
            issues=["Removed 20 duplicate postings."],
        ),
    )


def test_all_sections_and_band() -> None:
    md = render_brief(brief(SalaryBand(low=110_000, high=150_000, currency="USD")))
    assert all(s in md for s in SECTIONS)
    assert "$110,000 to $150,000 a year" in md
    assert "_High confidence, 1 posting._" in md
    assert "**Competitive** (Medium confidence)" in md
    assert "no questions were asked" in md
    assert "Lead the job description with:** Python, AWS" in md


def test_no_band_explains_why_and_lists_questions() -> None:
    qa = [QAPair(question="Which kind of engineer?", answer="Software")]
    md = render_brief(brief(None, qa))
    assert "Salary band:** not given. Only 3 postings disclosed" in md
    assert "- Which kind of engineer?: Software" in md


def test_stop_message() -> None:
    md = render_stop("Adzuna does not cover Kenya.", RunNotes())
    assert md.startswith("# No brief this time")
    assert "Adzuna does not cover Kenya." in md
