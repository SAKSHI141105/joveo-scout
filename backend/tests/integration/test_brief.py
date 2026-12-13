"""The brief end to end from dedupe: wording checks, regenerate once, safe template, outputs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from scout.cli import write_outputs
from scout.domain.brief import MarketBrief
from scout.ports.llm import StructuredOutputError
from tests.fakes.analyst import AnalystModels, make_postings, run_from_dedupe

SECTIONS = ["## Summary", "## Insights", "## Recommendations", "## Hiring outlook", "## Run notes"]


def draft(**changes: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "summary": (
            "{location} has {relevant_count} relevant {role} postings. "
            "Pay centres on {salary_median} a year."
        ),
        "insights": [
            {"insight_id": "demand_volume", "finding": "{distinct_employers} employers hire."},
            {"insight_id": "pay_band", "finding": "Most pay {salary_p25} to {salary_p75}."},
            {"insight_id": "top_skills", "finding": "{skill_1} leads at {skill_1_share}."},
            {"insight_id": "seniority_mix", "finding": "{top_seniority} roles lead."},
        ],
        "recommended_title": "Data Analyst",
        "outlook_reason": "Many different employers want this profile at once.",
    }
    base.update(changes)
    return base


async def test_valid_wording_is_filled_from_stats() -> None:
    postings = make_postings(60)
    models = AnalystModels(postings, briefs=[draft()])
    out = await run_from_dedupe(models, postings)

    brief: MarketBrief = out["brief"]
    assert out["brief_attempts"] == 1
    assert brief.summary.startswith("Bangalore has 54 relevant Data Analyst postings.")
    assert "₹" in brief.summary
    assert brief.recommendations.job_title == "Data Analyst"
    assert brief.recommendations.salary_band is not None
    assert brief.recommendations.top_skills[0] == "SQL"
    assert brief.hiring_outlook.label in {"Favourable", "Competitive", "Hard to fill"}
    assert brief.run_notes.postings_relevant == 54
    for insight in brief.insights:
        assert insight.evidence_ids
        assert insight.confidence in {"High", "Medium", "Low"}
    markdown = out["brief_markdown"]
    assert all(section in markdown for section in SECTIONS)
    # The model saw values, but every number in its wording came from a placeholder.
    sent = json.loads(models.brief_inputs[0].removeprefix("<input>").removesuffix("</input>"))
    assert sent["placeholders"]["relevant_count"] == "54"


async def test_typed_number_regenerates_once_with_feedback() -> None:
    postings = make_postings(60)
    bad = draft(summary="Bangalore has 54 roles. Pay centres on {salary_median}.")
    models = AnalystModels(postings, briefs=[bad, draft()])
    out = await run_from_dedupe(models, postings)

    assert out["brief_attempts"] == 2
    second = json.loads(models.brief_inputs[1].removeprefix("<input>").removesuffix("</input>"))
    assert "typed number" in second["feedback"]
    assert out["brief"].summary.startswith("Bangalore has 54 relevant")
    assert not any("plain template" in n for n in out["brief"].run_notes.issues)


async def test_two_bad_drafts_fall_back_to_safe_template() -> None:
    postings = make_postings(60)
    bad = draft(outlook_reason="Over 40 firms are hiring.")
    out = await run_from_dedupe(AnalystModels(postings, briefs=[bad, bad]), postings)

    brief = out["brief"]
    assert out["brief_attempts"] == 2
    assert brief.summary.startswith("There are 54 relevant Data Analyst postings in Bangalore.")
    assert any("failed the number checks twice" in n for n in brief.run_notes.issues)


async def test_model_down_uses_safe_template() -> None:
    postings = make_postings(60)
    models = AnalystModels(postings, briefs=[StructuredOutputError("down")])
    out = await run_from_dedupe(models, postings)
    assert out["brief_attempts"] == 1
    assert any("language model was unavailable" in n for n in out["brief"].run_notes.issues)


async def test_zero_postings_produces_honest_brief() -> None:
    out = await run_from_dedupe(AnalystModels([]), [])
    brief = out["brief"]
    assert "No relevant postings" in brief.summary
    assert brief.insights == []
    assert brief.recommendations.salary_band is None
    assert brief.hiring_outlook.confidence == "Low"
    assert all(section in out["brief_markdown"] for section in SECTIONS)


async def test_outputs_written(tmp_path: Path) -> None:
    postings = make_postings(30)
    out = await run_from_dedupe(AnalystModels(postings, briefs=[draft()]), postings)
    out["__next__"] = []
    written = write_outputs(out, tmp_path / "t1")
    assert sorted(p.name for p in written) == [
        "brief.json",
        "brief.md",
        "postings.json",
        "questions.json",
    ]
    brief = MarketBrief.model_validate_json((tmp_path / "t1" / "brief.json").read_text())
    evidence = json.loads((tmp_path / "t1" / "postings.json").read_text())
    ids = {p["id"] for p in evidence}
    for insight in brief.insights:
        assert set(insight.evidence_ids) <= ids
    assert write_outputs({"__next__": ["ask_user"]}, tmp_path / "t2") == []


class FixedFx:
    def __init__(self, rate: float | None) -> None:
        self.calls: list[tuple[str, str]] = []
        self._rate = rate

    async def rate(self, base: str, quote: str) -> Any:
        from scout.ports.fx import FxError, FxQuote

        self.calls.append((base, quote))
        if self._rate is None:
            raise FxError("The exchange rate service could not be reached.")
        return FxQuote(base, quote, self._rate, "2026-12-11", "Frankfurter (test)")


async def test_salaries_are_converted_to_the_chosen_currency() -> None:
    postings = make_postings(60)
    fx = FixedFx(0.012)
    out = await run_from_dedupe(
        AnalystModels(postings, briefs=[draft()]), postings, fx=fx, display_currency="USD"
    )
    assert fx.calls == [("INR", "USD")]
    salary = out["stats"].salary
    assert salary.currency == "USD"
    assert salary.converted_from == "INR"
    band = out["brief"].recommendations.salary_band
    assert band.currency == "USD"
    assert "$" in out["brief"].summary
    assert "₹" not in out["brief"].summary
    assert any("1 INR = 0.012 USD" in a for a in out["brief"].run_notes.assumptions)


async def test_rate_failure_keeps_the_local_currency() -> None:
    postings = make_postings(60)
    out = await run_from_dedupe(
        AnalystModels(postings, briefs=[draft()]),
        postings,
        fx=FixedFx(None),
        display_currency="USD",
    )
    assert out["stats"].salary.currency == "INR"
    assert "₹" in out["brief"].summary
    assert any("stay in INR" in n for n in out["brief"].run_notes.issues)


async def test_no_conversion_without_a_chosen_currency() -> None:
    postings = make_postings(60)
    fx = FixedFx(0.012)
    out = await run_from_dedupe(AnalystModels(postings, briefs=[draft()]), postings, fx=fx)
    assert fx.calls == []
    assert out["stats"].salary.currency == "INR"


async def test_key_figures_carry_values_confidence_and_evidence() -> None:
    postings = make_postings(60)
    out = await run_from_dedupe(AnalystModels(postings, briefs=[draft()]), postings)
    brief: MarketBrief = out["brief"]
    figures = {f.id: f for f in brief.figures}
    assert list(figures) == [
        "relevant_postings",
        "median_salary",
        "salary_band",
        "disclosure_share",
    ]
    assert figures["relevant_postings"].value == "54"
    assert figures["median_salary"].value.startswith("₹")
    assert " to " in figures["salary_band"].value
    assert figures["disclosure_share"].value.endswith("%")
    for figure in brief.figures:
        assert figure.evidence_ids
        assert figure.confidence in {"High", "Medium", "Low"}
    # Each figure's text also appears in the brief's own wording or is a plain count.
    assert figures["median_salary"].value in brief.summary
