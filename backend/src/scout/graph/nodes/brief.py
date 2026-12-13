"""Write the brief's wording with placeholders, then check it before it is accepted."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.runtime import Runtime

from scout.adapters.demo import DEMO_NOTE
from scout.analysis.confidence import Thresholds
from scout.analysis.insights import BriefPlan, plan_brief
from scout.analysis.narrative import check, fill, matching_title, safe_narrative
from scout.domain.analysis import MarketStats
from scout.domain.brief import (
    BriefCharts,
    BriefNarrative,
    FreshnessChart,
    HiringOutlook,
    Insight,
    KeyFigure,
    MarketBrief,
    Recommendations,
    RunNotes,
    SalaryBand,
    SalaryChart,
    SeekerChart,
)
from scout.domain.models import COUNTRY_NAMES
from scout.graph.deps import ScoutContext
from scout.graph.nodes import Update
from scout.graph.prompts import load
from scout.graph.state import ScoutState
from scout.logging import get_logger
from scout.ports.llm import StructuredOutputError
from scout.render import format as fmt

log = get_logger(__name__)

MAX_ATTEMPTS = 2
TOP_SKILLS = 5


def location_label(state: ScoutState) -> str:
    plan = state.get("search_plan")
    parsed = state.get("parsed_request")
    if plan is not None:
        if plan.location.strip():
            return plan.location.strip()
        country = COUNTRY_NAMES.get(plan.country_code.lower())
        if country:
            return f"all of {country}"
    return parsed.location if parsed else ""


def brief_plan(state: ScoutState, thresholds: Thresholds) -> BriefPlan:
    parsed = state.get("parsed_request")
    role = parsed.role if parsed else ""
    stats = state.get("stats") or MarketStats.model_validate({"salary": {"currency": ""}})
    return plan_brief(stats, role, location_label(state), thresholds)


def narrative_input(plan: BriefPlan, feedback: str | None) -> str:
    payload = {
        "role": plan.role,
        "location": plan.location,
        "placeholders": plan.globals,
        "insights": [
            {
                "id": s.id,
                "dimension": s.dimension,
                "confidence": s.confidence,
                "postings_count": s.postings_count,
                "facts": s.facts,
            }
            for s in plan.insights
        ],
        "candidate_titles": plan.candidate_titles,
        "outlook": {
            "label": plan.outlook.label,
            "rule": plan.outlook.rule,
            "confidence": plan.outlook_confidence,
        },
        "feedback": feedback,
    }
    return f"<input>{json.dumps(payload, ensure_ascii=False)}</input>"


async def write_brief(state: ScoutState, *, runtime: Runtime[ScoutContext]) -> Update:
    attempts = state.get("brief_attempts", 0) + 1
    plan = brief_plan(state, Thresholds.from_settings(runtime.context.settings))
    if not plan.insights:
        # Nothing was found: no wording to ask for, the plain template says so honestly.
        return {"brief_attempts": attempts, "brief_draft": None}
    if runtime.context.demo:
        # No language model in demo mode: the plain template words the brief.
        return {"brief_attempts": attempts, "brief_draft": None}
    messages = [
        SystemMessage(content=load("brief")),
        HumanMessage(content=narrative_input(plan, state.get("brief_feedback"))),
    ]
    try:
        result = await runtime.context.models.structured(BriefNarrative, messages, task="brief")
    except StructuredOutputError as exc:
        log.warning("brief wording failed: %s", exc)
        return {
            "brief_attempts": attempts,
            "brief_draft": None,
            "run_notes": [
                "The brief's wording comes from a plain template because the language model "
                "was unavailable for that step."
            ],
        }
    return {"brief_attempts": attempts, "brief_draft": result.value, "run_notes": result.notes}


CHART_SKILLS = 10
CHART_EMPLOYERS = 5


def charts(stats: MarketStats) -> BriefCharts:
    """Chart data for the web app, copied from the stats. Every value is computed by code."""
    salary = stats.salary
    salary_chart = None
    if (
        salary.band_available
        and salary.minimum is not None
        and salary.p25 is not None
        and salary.median is not None
        and salary.p75 is not None
        and salary.maximum is not None
    ):
        salary_chart = SalaryChart(
            currency=salary.currency,
            period=salary.period,
            minimum=salary.minimum,
            p25=salary.p25,
            median=salary.median,
            p75=salary.p75,
            maximum=salary.maximum,
            n_disclosed=salary.n_disclosed,
            evidence_ids=salary.evidence_ids,
        )
    recency = stats.recency
    freshness = None
    if recency.n_dated:
        freshness = FreshnessChart(
            n_dated=recency.n_dated,
            share_7d=recency.share_7d,
            share_30d=recency.share_30d,
            stale_share=recency.stale_share,
            median_age_days=recency.median_age_days,
        )
    seeker = None
    if stats.seeker.n_postings:
        seeker = SeekerChart(
            stats=stats.seeker,
            pay_disclosed_share=salary.disclosure_share,
            n_pay_disclosed=salary.n_disclosed,
            n_pay_predicted=salary.n_predicted_excluded,
            n_pay_missing=salary.n_missing,
        )
    return BriefCharts(
        skills=stats.skills[:CHART_SKILLS],
        seniority=stats.seniority_mix,
        work_mode=stats.work_mode_mix,
        employers=stats.demand.top_employers[:CHART_EMPLOYERS],
        salary=salary_chart,
        freshness=freshness,
        seeker=seeker,
    )


def key_figures(plan: BriefPlan, stats: MarketStats) -> list[KeyFigure]:
    """Up to four headline numbers, each with the confidence and postings of its insight."""
    by_id = {spec.id: spec for spec in plan.insights}
    demand = by_id.get("demand_volume")
    pay = by_id.get("pay_band")
    salary = stats.salary
    figures: list[KeyFigure] = []
    if demand is not None:
        figures.append(
            KeyFigure(
                id="relevant_postings",
                label="relevant postings",
                value=fmt.count(stats.demand.relevant_count),
                confidence=demand.confidence,
                evidence_ids=demand.evidence_ids,
            )
        )
    if pay is not None and salary.band_available and salary.median is not None:
        assert salary.p25 is not None and salary.p75 is not None
        figures += [
            KeyFigure(
                id="median_salary",
                label="median salary a year",
                value=fmt.money(salary.median, salary.currency),
                confidence=pay.confidence,
                evidence_ids=pay.evidence_ids,
            ),
            KeyFigure(
                id="salary_band",
                label="middle 50% of salaries",
                value=(
                    f"{fmt.money(salary.p25, salary.currency)} to "
                    f"{fmt.money(salary.p75, salary.currency)}"
                ),
                confidence=pay.confidence,
                evidence_ids=pay.evidence_ids,
            ),
        ]
    if demand is not None and salary.n_relevant:
        figures.append(
            KeyFigure(
                id="disclosure_share",
                label="of postings show pay",
                value=fmt.percent(salary.disclosure_share),
                confidence=demand.confidence,
                evidence_ids=list(salary.evidence_ids),
            )
        )
    return figures


def assemble(plan: BriefPlan, narrative: BriefNarrative, stats: MarketStats) -> MarketBrief:
    """Code builds the brief: the narrative only supplies words, filled from computed values."""
    values = plan.placeholders()
    findings = {i.insight_id: i.finding for i in narrative.insights}
    salary = stats.salary
    band = None
    if salary.band_available and salary.p25 is not None and salary.p75 is not None:
        band = SalaryBand(low=salary.p25, high=salary.p75, currency=salary.currency)
    return MarketBrief(
        role=plan.role,
        location=plan.location,
        generated_at=datetime.now(UTC),
        summary=fill(narrative.summary, values),
        insights=[
            Insight(
                id=spec.id,
                dimension=spec.dimension,
                finding=fill(findings.get(spec.id, spec.template), values),
                confidence=spec.confidence,
                postings_count=spec.postings_count,
                evidence_ids=spec.evidence_ids,
            )
            for spec in plan.insights
        ],
        recommendations=Recommendations(
            job_title=matching_title(narrative, plan),
            salary_band=band,
            salary_band_note=None if band else salary.note,
            top_skills=[item.name for item in stats.skills[:TOP_SKILLS]],
        ),
        hiring_outlook=HiringOutlook(
            label=plan.outlook.label,
            reason=narrative.outlook_reason.strip(),
            confidence=plan.outlook_confidence,
            signals=plan.outlook_signals,
        ),
        run_notes=RunNotes(),
        figures=key_figures(plan, stats),
        charts=charts(stats),
    )


async def validate_brief(state: ScoutState, *, runtime: Runtime[ScoutContext]) -> Update:
    plan = brief_plan(state, Thresholds.from_settings(runtime.context.settings))
    stats = state.get("stats") or MarketStats.model_validate({"salary": {"currency": ""}})
    draft = state.get("brief_draft")
    notes: list[str] = []
    narrative = safe_narrative(plan)
    if draft is not None:
        problems = check(draft, plan)
        if not problems:
            narrative = draft
        elif state.get("brief_attempts", 0) < MAX_ATTEMPTS:
            return {"brief_valid": False, "brief_feedback": " ".join(problems)}
        else:
            log.warning("brief wording rejected twice: %s", problems)
            notes.append(
                "The brief's wording comes from a plain template because the model's wording "
                "failed the number checks twice."
            )
    update: Update = {
        "brief_valid": True,
        "brief_feedback": None,
        "brief": assemble(plan, narrative, stats),
    }
    if runtime.context.demo:
        update["brief"] = update["brief"].model_copy(update={"demo": True})
        notes.insert(0, DEMO_NOTE)
    if notes:
        update["run_notes"] = notes
    return update
