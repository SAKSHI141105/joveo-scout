"""Write the brief's wording with placeholders, then check it before it is accepted."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.runtime import Runtime

from scout.analysis.confidence import Thresholds
from scout.analysis.insights import BriefPlan, plan_brief
from scout.analysis.narrative import check, fill, matching_title, safe_narrative
from scout.domain.analysis import MarketStats
from scout.domain.brief import (
    BriefNarrative,
    HiringOutlook,
    Insight,
    MarketBrief,
    Recommendations,
    RunNotes,
    SalaryBand,
)
from scout.domain.models import COUNTRY_NAMES
from scout.graph.deps import ScoutContext
from scout.graph.nodes import Update
from scout.graph.prompts import load
from scout.graph.state import ScoutState
from scout.logging import get_logger
from scout.ports.llm import StructuredOutputError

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
    if notes:
        update["run_notes"] = notes
    return update
