"""Assemble the final brief, or a clear explanation when the run had to stop early."""

from __future__ import annotations

from langgraph.runtime import Runtime

from scout.domain.analysis import MarketStats, SalaryStats
from scout.domain.brief import RunNotes
from scout.graph.deps import ScoutContext
from scout.graph.memory import remembers, save_prefs
from scout.graph.nodes import Update
from scout.graph.state import ScoutState
from scout.render.markdown import render_brief, render_stop

SNIPPET_CAVEAT = (
    "Skills come from the short posting text the job board provides, so less common skills "
    "may be undercounted."
)

PERIOD_WORD = {"hour": "hourly", "day": "daily", "week": "weekly", "month": "monthly"}


def unique(items: list[str]) -> list[str]:
    return list(dict.fromkeys(i.strip() for i in items if i and i.strip()))


def salary_notes(s: SalaryStats) -> list[str]:
    notes = []
    if s.n_predicted_excluded:
        notes.append(
            f"{s.n_predicted_excluded} postings showed only a salary estimated by the job board, "
            "so they were left out of pay figures."
        )
    if s.conversions:
        parts = [f"{n} {PERIOD_WORD.get(p, p)}" for p, n in s.conversions.items()]
        notes.append(f"Converted to annual pay: {', '.join(parts)}.")
    if s.n_period_guessed:
        notes.append(
            f"For {s.n_period_guessed} of those the pay period was not stated and was judged "
            "from the size of the figure."
        )
    if s.n_outliers_excluded:
        notes.append(
            f"{s.n_outliers_excluded} salaries far from the rest were left out as likely errors."
        )
    if s.note:
        notes.append(s.note)
    return notes


def run_notes(state: ScoutState) -> RunNotes:
    stats: MarketStats | None = state.get("stats")
    merged = state.get("merged_analysis")
    issues = list(state.get("run_notes") or [])
    issues += state.get("fetch_errors") or []
    if state.get("duplicates_removed"):
        issues.append(f"Removed {state['duplicates_removed']} duplicate postings.")
    if stats is not None:
        issues += salary_notes(stats.salary)
    if merged is not None and merged.analysed_ids:
        issues.append(SNIPPET_CAVEAT)
    return RunNotes(
        questions_and_answers=state.get("clarification_answers") or [],
        postings_fetched=len(state.get("postings") or []),
        postings_unique=len(state.get("deduped_postings") or []),
        postings_relevant=len(stats.relevant_ids) if stats else 0,
        postings_analysed=len(merged.analysed_ids) if merged else 0,
        searches=unique(state.get("searches") or []),
        broaden_attempts=unique(state.get("broaden_history") or []),
        assumptions=unique(state.get("assumptions") or []),
        issues=unique(issues),
    )


async def remember(state: ScoutState, runtime: Runtime[ScoutContext]) -> list[str]:
    """Save a currency the user named, so their next run uses it without asking."""
    code = state.get("display_currency")
    user_id = state.get("user_id")
    if state.get("currency_source") != "request" or not code or not remembers(user_id):
        return []
    if await save_prefs(runtime.store, user_id, {"currency": code}):
        return [f"I'll show salaries in {code} in your next runs too."]
    return []


async def finalize(state: ScoutState, *, runtime: Runtime[ScoutContext]) -> Update:
    saved = await remember(state, runtime)
    notes = run_notes(state)
    if saved:
        notes = notes.model_copy(update={"assumptions": [*notes.assumptions, *saved]})
    brief = state.get("brief")
    if state.get("stop_reason") or brief is None:
        reason = state.get("stop_reason") or "The run ended before a brief could be written."
        return {"brief_markdown": render_stop(reason, notes)}
    brief = brief.model_copy(update={"run_notes": notes})
    return {"brief": brief, "brief_markdown": render_brief(brief)}
