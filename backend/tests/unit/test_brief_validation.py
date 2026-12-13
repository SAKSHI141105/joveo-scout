"""The number checks on the LLM's wording, and the safe template."""

from __future__ import annotations

from typing import Any

import pytest

from scout.analysis.insights import BriefPlan, plan_brief
from scout.analysis.narrative import check, fill, safe_narrative, sentence_count
from scout.domain.analysis import CountItem, DemandStats, MarketStats, RecencyStats, SalaryStats
from scout.domain.brief import BriefNarrative


def stats(relevant: int = 40) -> MarketStats:
    ids = [f"adzuna:{i}" for i in range(relevant)]
    return MarketStats(
        relevant_ids=ids,
        demand=DemandStats(
            relevant_count=relevant,
            analysed_count=relevant,
            distinct_employers=12,
            top_employers=[CountItem(name="Acme", count=6, share=0.15, evidence_ids=ids[:6])],
            top3_share=0.35,
            fresh_volume=30,
            market_volume=1834,
        ),
        salary=SalaryStats(
            currency="INR",
            n_relevant=relevant,
            n_disclosed=20,
            disclosure_share=0.5,
            median=900_000,
            p25=700_000,
            p75=1_100_000,
            band_available=True,
            evidence_ids=ids[:20],
        ),
        recency=RecencyStats(
            n_dated=relevant,
            median_age_days=12,
            share_30d=0.75,
            stale_share=0.25,
            fresh_ids=ids[:30],
            stale_ids=ids[30:],
        ),
        skills=[
            CountItem(name="SQL", count=30, share=0.75, evidence_ids=ids[:30]),
            CountItem(name="Excel", count=20, share=0.5, evidence_ids=ids[:20]),
        ],
        titles=[CountItem(name="Data Analyst", count=30, share=0.75)],
    )


@pytest.fixture
def plan() -> BriefPlan:
    return plan_brief(stats(), "Data Analyst", "Bangalore")


def good(plan: BriefPlan, **changes: Any) -> BriefNarrative:
    base = {
        "summary": "Bangalore has {relevant_count} open roles. Pay centres on {salary_median}.",
        "insights": [
            {"insight_id": s.id, "finding": f"This holds for {s.id.replace('_', ' ')}."}
            for s in plan.insights
        ],
        "recommended_title": "data analyst",
        "outlook_reason": "Many different employers are hiring for this profile.",
    }
    base.update(changes)
    return BriefNarrative.model_validate(base)


def test_good_draft_passes(plan: BriefPlan) -> None:
    assert check(good(plan), plan) == []


def test_typed_number_rejected(plan: BriefPlan) -> None:
    draft = good(plan, summary="Bangalore has 412 open roles. Pay centres on {salary_median}.")
    assert any("typed number" in p for p in check(draft, plan))


def test_unknown_placeholder_rejected(plan: BriefPlan) -> None:
    draft = good(plan, summary="Bangalore has {open_roles} roles. Pay is {salary_median}.")
    assert any("unknown placeholders: open_roles" in p for p in check(draft, plan))


def test_stray_brace_rejected(plan: BriefPlan) -> None:
    draft = good(plan, summary="Bangalore has {Relevant Count} roles. Pay is {salary_median}.")
    assert any("brace" in p for p in check(draft, plan))


@pytest.mark.parametrize(
    "summary",
    ["Only one sentence here.", "One. Two. Three. Four sentences is too many."],
)
def test_summary_sentence_count(plan: BriefPlan, summary: str) -> None:
    assert any("2 to 3 sentences" in p for p in check(good(plan, summary=summary), plan))


def test_insight_placeholder_must_be_in_scope(plan: BriefPlan) -> None:
    items = [
        {
            "insight_id": s.id,
            "finding": "Pay is {salary_median}." if s.id == "top_skills" else "Ok.",
        }
        for s in plan.insights
    ]
    problems = check(good(plan, insights=items), plan)
    assert any("Insight top_skills uses unknown placeholders: salary_median" in p for p in problems)


def test_missing_extra_and_repeated_insights(plan: BriefPlan) -> None:
    items = [{"insight_id": "top_skills", "finding": "a."}] * 2 + [
        {"insight_id": "vibes", "finding": "b."}
    ]
    problems = " ".join(check(good(plan, insights=items), plan))
    assert "Insights missing" in problems
    assert "Unknown insight ids: vibes" in problems
    assert "written twice: top_skills" in problems


def test_title_must_be_a_candidate(plan: BriefPlan) -> None:
    problems = check(good(plan, recommended_title="Data Wizard"), plan)
    assert any("candidate titles" in p for p in problems)


def test_outlook_reason_rules(plan: BriefPlan) -> None:
    assert check(good(plan, outlook_reason="Over 40 firms hire."), plan)
    assert check(good(plan, outlook_reason="It is {relevant_count} strong."), plan)
    assert check(good(plan, outlook_reason="word " * 40), plan)


def test_safe_template_always_passes(plan: BriefPlan) -> None:
    assert check(safe_narrative(plan), plan) == []
    empty = plan_brief(stats(0), "Glassblower", "Shimla")
    assert check(safe_narrative(empty), empty) == []


def test_fill_uses_formatted_values(plan: BriefPlan) -> None:
    text = fill("Median {salary_median}, {relevant_count} roles, {unknown}.", plan.placeholders())
    assert text == "Median ₹9 lakh, 40 roles, {unknown}."


def test_sentence_count_ignores_values_inside_placeholders() -> None:
    assert sentence_count("Median is {salary_median}. Range is wide.") == 2
    assert sentence_count("No full stop") == 1
    assert sentence_count("") == 0


def test_no_postings_plan_is_honest() -> None:
    empty = plan_brief(stats(0), "Glassblower", "Shimla")
    assert empty.insights == []
    assert empty.outlook_confidence == "Low"
    assert "no matching postings" in empty.outlook.rule


def test_insight_confidence_and_evidence(plan: BriefPlan) -> None:
    by_id = {s.id: s for s in plan.insights}
    assert by_id["demand_volume"].confidence == "High"
    assert by_id["pay_band"].confidence == "Medium"  # 20 salaries
    assert by_id["pay_band"].postings_count == 20
    assert by_id["top_skills"].facts["skill_1"] == "SQL"
    assert all(s.evidence_ids for s in plan.insights)
