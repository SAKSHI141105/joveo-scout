"""Which insights a brief can make, and the formatted facts behind each one.

Code decides what is worth saying and how sure we are. The LLM only words it, using the
placeholders listed here. Every placeholder value is a formatted string from ``stats``.
"""

from __future__ import annotations

from dataclasses import dataclass

from scout.analysis.confidence import (
    DEFAULT,
    Thresholds,
    confidence_for,
    demand_consistent,
    salary_consistent,
    skill_consistent,
)
from scout.analysis.outlook import OutlookDecision, OutlookSignals, decide_outlook
from scout.analysis.salary import pay_dispersion
from scout.domain.analysis import MarketStats
from scout.domain.brief import Confidence, Dimension
from scout.render import format as fmt


@dataclass(frozen=True)
class InsightSpec:
    id: str
    dimension: Dimension
    confidence: Confidence
    postings_count: int
    evidence_ids: list[str]
    facts: dict[str, str]  # placeholder name -> formatted value, for this insight only
    template: str  # the safe wording, used when the LLM's wording is rejected


@dataclass(frozen=True)
class BriefPlan:
    """Everything the narrative may refer to, computed before any wording is written."""

    role: str
    location: str
    insights: list[InsightSpec]
    globals: dict[str, str]
    candidate_titles: list[str]
    outlook: OutlookDecision
    outlook_confidence: Confidence
    outlook_signals: dict[str, float | int | None]
    summary_template: str

    def placeholders(self) -> dict[str, str]:
        """Every placeholder that may appear anywhere, with its value."""
        values = dict(self.globals)
        for spec in self.insights:
            values.update(spec.facts)
        return values


def outlook_signals(stats: MarketStats) -> OutlookSignals:
    return OutlookSignals(
        fresh_volume=stats.demand.fresh_volume,
        employer_breadth=stats.demand.distinct_employers,
        top3_share=stats.demand.top3_share,
        stale_share=stats.recency.stale_share,
        pay_dispersion=pay_dispersion(stats.salary),
    )


def _demand(stats: MarketStats, t: Thresholds) -> InsightSpec:
    d = stats.demand
    facts = {
        "relevant_count": fmt.count(d.relevant_count),
        "distinct_employers": fmt.count(d.distinct_employers),
    }
    template = "{relevant_count} relevant postings came from {distinct_employers} employers"
    if d.top_employers:
        top = d.top_employers[0]
        facts["top_employer"] = top.name
        facts["top_employer_share"] = fmt.percent(top.share)
        template += ", and the largest, {top_employer}, posted {top_employer_share} of them"
    if d.market_volume:
        facts["market_volume"] = fmt.count(d.market_volume)
        template += ", out of {market_volume} ads the job board lists for the main title"
    return InsightSpec(
        id="demand_volume",
        dimension="demand",
        confidence=confidence_for(d.relevant_count, demand_consistent(d.distinct_employers, t), t),
        postings_count=d.relevant_count,
        evidence_ids=list(stats.relevant_ids),
        facts=facts,
        template=template + ".",
    )


def _recency(stats: MarketStats, t: Thresholds) -> InsightSpec | None:
    r = stats.recency
    if not r.n_dated or r.median_age_days is None:
        return None
    return InsightSpec(
        id="demand_recency",
        dimension="demand",
        confidence=confidence_for(r.n_dated, True, t),
        postings_count=r.n_dated,
        evidence_ids=[*r.fresh_ids, *r.stale_ids],
        facts={
            "share_last_30_days": fmt.percent(r.share_30d),
            "median_age": fmt.days(r.median_age_days),
            "stale_share": fmt.percent(r.stale_share),
        },
        template=(
            "{share_last_30_days} of dated postings appeared in the last month, the typical "
            "posting is {median_age} old, and {stale_share} have stayed open longer than a month."
        ),
    )


def _pay(stats: MarketStats, t: Thresholds) -> InsightSpec:
    s = stats.salary
    facts = {
        "disclosure_share": fmt.percent(s.disclosure_share),
        "salaries_disclosed": fmt.count(len(s.evidence_ids)),
    }
    if s.band_available:
        assert s.median is not None and s.p25 is not None and s.p75 is not None
        facts.update(
            salary_median=fmt.money(s.median, s.currency),
            salary_p25=fmt.money(s.p25, s.currency),
            salary_p75=fmt.money(s.p75, s.currency),
        )
        consistent = salary_consistent(pay_dispersion(s), t)
        template = (
            "Across {salaries_disclosed} postings that disclosed pay, the middle half runs from "
            "{salary_p25} to {salary_p75} a year, with a median of {salary_median}."
        )
    else:
        consistent = False
        template = (
            "Only {disclosure_share} of postings disclosed pay, too few for a reliable salary band."
        )
    return InsightSpec(
        id="pay_band",
        dimension="compensation",
        confidence=confidence_for(len(s.evidence_ids), consistent, t),
        postings_count=len(s.evidence_ids),
        evidence_ids=list(s.evidence_ids),
        facts=facts,
        template=template,
    )


def _skills(stats: MarketStats, t: Thresholds) -> InsightSpec | None:
    if not stats.skills:
        return None
    top = stats.skills[:3]
    facts: dict[str, str] = {}
    parts = []
    for i, item in enumerate(top, start=1):
        facts[f"skill_{i}"] = item.name
        facts[f"skill_{i}_share"] = fmt.percent(item.share)
        parts.append(f"{{skill_{i}}} ({{skill_{i}_share}})")
    parts[0] = "{skill_1} (in {skill_1_share} of relevant postings)"
    listed = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]
    n = stats.demand.relevant_count
    return InsightSpec(
        id="top_skills",
        dimension="skills",
        confidence=confidence_for(n, skill_consistent(top[0].share, t), t),
        postings_count=n,
        evidence_ids=list(top[0].evidence_ids),
        facts=facts,
        template=f"The skills asked for most often are {listed}.",
    )


def _seniority(stats: MarketStats, t: Thresholds) -> InsightSpec | None:
    labelled = sum(item.count for item in stats.seniority_mix)
    if not stats.seniority_mix or labelled == 0:
        return None
    top = stats.seniority_mix[0]
    return InsightSpec(
        id="seniority_mix",
        dimension="demand",
        confidence=confidence_for(labelled, True, t),
        postings_count=labelled,
        evidence_ids=list(top.evidence_ids),
        facts={"top_seniority": top.name, "top_seniority_share": fmt.percent(top.count / labelled)},
        template=(
            "Among postings that state a level, {top_seniority} roles are the most common at "
            "{top_seniority_share}."
        ),
    )


def candidate_titles(stats: MarketStats, role: str, limit: int = 8) -> list[str]:
    titles = [item.name for item in stats.titles[:limit]]
    if role and role.lower() not in {t.lower() for t in titles}:
        titles.append(role)
    return titles


def plan_brief(stats: MarketStats, role: str, location: str, t: Thresholds = DEFAULT) -> BriefPlan:
    decision = decide_outlook(outlook_signals(stats), t)
    d = stats.demand
    globals_ = {"role": role, "location": location, "relevant_count": fmt.count(d.relevant_count)}
    if d.relevant_count == 0:
        decision = OutlookDecision(
            "Favourable", "no matching postings were found, so there is no demand signal to read"
        )
        return BriefPlan(
            role=role,
            location=location,
            insights=[],
            globals=globals_,
            candidate_titles=[role],
            outlook=decision,
            outlook_confidence="Low",
            outlook_signals=outlook_signals(stats).as_dict(),
            summary_template=(
                "No relevant postings for {role} in {location} turned up in the searches made. "
                "A broader title or a larger area may give a usable picture."
            ),
        )
    specs = [
        spec
        for spec in (
            _demand(stats, t),
            _recency(stats, t),
            _pay(stats, t),
            _skills(stats, t),
            _seniority(stats, t),
        )
        if spec is not None
    ]
    pay = next(s for s in specs if s.id == "pay_band")
    pay_sentence = (
        "Disclosed salaries have a median of {salary_median} a year."
        if "salary_median" in pay.facts
        else "Too few postings disclosed pay to give a salary band."
    )
    return BriefPlan(
        role=role,
        location=location,
        insights=specs,
        globals=globals_,
        candidate_titles=candidate_titles(stats, role),
        outlook=decision,
        outlook_confidence=confidence_for(
            d.relevant_count, demand_consistent(d.distinct_employers, t), t
        ),
        outlook_signals=outlook_signals(stats).as_dict(),
        summary_template=(
            "There are {relevant_count} relevant {role} postings in {location}. " + pay_sentence
        ),
    )
