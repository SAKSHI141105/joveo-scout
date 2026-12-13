"""Check the LLM wording and fill its placeholders: where "no invented numbers" is enforced.

A draft passes only if every number in it is a placeholder we handed out. Digits typed by
the model, unknown placeholders and stray braces are all rejected with a reason that is fed
back for one more try. After that, the safe templates from ``insights.plan_brief`` are used.
"""

from __future__ import annotations

import re

from scout.analysis.insights import BriefPlan
from scout.domain.brief import BriefNarrative, InsightText

PLACEHOLDER = re.compile(r"\{([a-z0-9_]+)\}")
SENTENCE_END = re.compile(r"[.!?](?=\s|$)")
MAX_REASON = 160


def fill(text: str, values: dict[str, str]) -> str:
    """Replace each {name} with its value. Values are inserted as plain text, once."""
    return PLACEHOLDER.sub(lambda m: values.get(m.group(1), m.group(0)), text)


def sentence_count(template: str) -> int:
    """Count sentences on the template, where every figure is still a placeholder."""
    return len(SENTENCE_END.findall(template.strip())) or (1 if template.strip() else 0)


def text_problems(
    label: str, text: str, allowed: set[str], *, placeholders_ok: bool = True
) -> list[str]:
    problems = []
    if not text.strip():
        return [f"{label} is empty."]
    names = PLACEHOLDER.findall(text)
    unknown = sorted({n for n in names if n not in allowed})
    if unknown:
        problems.append(f"{label} uses unknown placeholders: {', '.join(unknown)}.")
    if names and not placeholders_ok:
        problems.append(f"{label} must not contain placeholders or numbers.")
    bare = PLACEHOLDER.sub("", text)
    if re.search(r"\d", bare):
        problems.append(f"{label} contains a typed number. Use a placeholder instead.")
    if "{" in bare or "}" in bare:
        problems.append(f"{label} has a brace that is not a valid placeholder.")
    return problems


def check(draft: BriefNarrative, plan: BriefPlan) -> list[str]:
    """Every reason the draft cannot be used. Empty means it passes."""
    allowed = set(plan.placeholders())
    problems = text_problems("The summary", draft.summary, allowed)
    n = sentence_count(draft.summary)
    if not 2 <= n <= 3:
        problems.append(f"The summary must be 2 to 3 sentences, not {n}.")

    wanted = [spec.id for spec in plan.insights]
    got = [i.insight_id for i in draft.insights]
    missing = [i for i in wanted if i not in got]
    extra = sorted({i for i in got if i not in wanted})
    repeated = sorted({i for i in got if got.count(i) > 1})
    if missing:
        problems.append(f"Insights missing: {', '.join(missing)}.")
    if extra:
        problems.append(f"Unknown insight ids: {', '.join(extra)}.")
    if repeated:
        problems.append(f"Insights written twice: {', '.join(repeated)}.")
    by_id = {spec.id: spec for spec in plan.insights}
    for item in draft.insights:
        spec = by_id.get(item.insight_id)
        if spec is None:
            continue
        scope = set(spec.facts) | set(plan.globals)
        problems += text_problems(f"Insight {item.insight_id}", item.finding, scope)
        if sentence_count(item.finding) > 2:
            problems.append(f"Insight {item.insight_id} must be one or two sentences.")

    titles = {t.lower(): t for t in plan.candidate_titles}
    if draft.recommended_title.strip().lower() not in titles:
        problems.append("The recommended title must be one of the candidate titles, exactly.")

    problems += text_problems(
        "The outlook reason", draft.outlook_reason, allowed, placeholders_ok=False
    )
    if len(draft.outlook_reason) > MAX_REASON:
        problems.append(f"The outlook reason must be under {MAX_REASON} characters.")
    return problems


def safe_narrative(plan: BriefPlan) -> BriefNarrative:
    """The plain wording used when the LLM's wording is missing or rejected twice."""
    reason = plan.outlook.rule
    return BriefNarrative(
        summary=plan.summary_template,
        insights=[InsightText(insight_id=s.id, finding=s.template) for s in plan.insights],
        recommended_title=plan.candidate_titles[0] if plan.candidate_titles else plan.role,
        outlook_reason=reason[:1].upper() + reason[1:] + ".",
    )


def matching_title(draft: BriefNarrative, plan: BriefPlan) -> str:
    """The candidate title as we spelled it, so the model cannot alter its casing."""
    titles = {t.lower(): t for t in plan.candidate_titles}
    return titles.get(draft.recommended_title.strip().lower(), draft.recommended_title.strip())
