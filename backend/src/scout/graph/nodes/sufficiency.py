"""Decide whether there is enough data to analyse, or whether to broaden the search.

Enough means at least MIN_RELEVANT_POSTINGS postings whose titles match the plan. Otherwise
broaden, at most MAX_BROADEN_RETRIES times and only while searches are left. After that the
run continues with what it has and says so plainly, rather than failing.
"""

from __future__ import annotations

from langgraph.runtime import Runtime

from scout.analysis.batching import batch_size_for
from scout.graph.deps import ScoutContext
from scout.graph.nodes import Update
from scout.graph.state import ScoutState


async def sufficiency_check(state: ScoutState, *, runtime: Runtime[ScoutContext]) -> Update:
    settings = runtime.context.settings
    unique = state.get("deduped_postings") or []
    relevant_ids = set(state.get("prefilter_relevant_ids") or [])
    retries = state.get("retry_count", 0)
    searches_left = settings.adzuna_max_calls_per_run - state.get("fetch_calls", 0)

    too_few = len(relevant_ids) < settings.min_relevant_postings
    if too_few and retries < settings.max_broaden_retries and searches_left > 0:
        return {"sufficiency": "broaden"}

    # Analyse title matches first, then the rest (the model decides final relevance).
    ordered = [p for p in unique if p.id in relevant_ids] + [
        p for p in unique if p.id not in relevant_ids
    ]
    queue = ordered[: settings.max_postings_to_analyse]
    update: Update = {
        "sufficiency": "enough" if queue else "empty",
        "analysis_queue": queue,
        "batch_size": batch_size_for(settings.batch_token_budget),
    }
    notes = []
    if len(relevant_ids) < settings.min_relevant_postings:
        tries = f" after {retries} broader searches" if retries else ""
        notes.append(
            f"Only {len(relevant_ids)} postings with a matching title were found{tries}, "
            f"below the {settings.min_relevant_postings} I aim for, so treat the results as "
            "directional."
        )
    if len(ordered) > len(queue):
        notes.append(
            f"Analysed {len(queue)} of {len(ordered)} unique postings, title matches first."
        )
    if notes:
        update["run_notes"] = notes
    return update
