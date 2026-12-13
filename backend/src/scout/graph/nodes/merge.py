"""Combine parallel batch results and merge skill synonyms into canonical names."""

from __future__ import annotations

import json

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.runtime import Runtime

from scout.analysis.skills import apply_merge_groups, canonical_skills, unknown_keys
from scout.domain.analysis import BatchResult, MergedAnalysis, PostingExtraction, SkillMerge
from scout.graph.deps import ScoutContext
from scout.graph.nodes import Update
from scout.graph.prompts import load
from scout.graph.state import ScoutState
from scout.logging import get_logger
from scout.ports.llm import ChatModels, StructuredOutputError

log = get_logger(__name__)

MAX_MERGE_INPUT = 300  # unknown spellings sent to the merge call, most are singletons anyway


def combine(
    results: list[BatchResult], queued_ids: list[str]
) -> tuple[dict[str, PostingExtraction], list[str]]:
    """Items by posting id across batches, plus the ids of failed batches.

    Batch order does not matter: the result is keyed by id and later read in queue order.
    """
    items: dict[str, PostingExtraction] = {}
    failed: list[str] = []
    for result in sorted(results, key=lambda r: r.batch_id):
        if result.failed:
            failed.extend(result.posting_ids)
            continue
        for item in result.items:
            items.setdefault(item.posting_id, item)
    order = {pid: i for i, pid in enumerate(queued_ids)}
    ordered = dict(sorted(items.items(), key=lambda kv: order.get(kv[0], len(order))))
    return ordered, failed


async def merge_variants(
    models: ChatModels, unknown: list[str]
) -> tuple[dict[str, str], list[str]]:
    """One LLM call that groups spellings of the same skill, trusted only within the list."""
    if len(unknown) < 2:
        return {}, []
    sent = unknown[:MAX_MERGE_INPUT]
    messages = [
        SystemMessage(content=load("merge_skills")),
        HumanMessage(content=f"<skills>{json.dumps(sent, ensure_ascii=False)}</skills>"),
    ]
    try:
        result = await models.structured(SkillMerge, messages, task="merge_skills")
    except StructuredOutputError as exc:
        log.warning("skill merge failed: %s", exc)
        return {}, [
            "Skill spellings were merged with a fixed list only, because the language model "
            "was unavailable for that step."
        ]
    return apply_merge_groups(result.value.groups, sent), result.notes


async def merge_analysis(state: ScoutState, *, runtime: Runtime[ScoutContext]) -> Update:
    queue = state.get("analysis_queue") or []
    queued_ids = [p.id for p in queue]
    items, failed_ids = combine(state.get("batch_results") or [], queued_ids)
    notes: list[str] = []

    if not queue:
        return {"merged_analysis": MergedAnalysis()}

    if not items:
        # Every batch failed: fall back to the title check, with no skills or seniority.
        title_matches = set(state.get("prefilter_relevant_ids") or [])
        relevant = [pid for pid in queued_ids if pid in title_matches]
        notes.append(
            "The language model could not read the postings, so relevance comes from a title "
            "match only and skills, seniority and work mode are missing."
        )
        merged = MergedAnalysis(relevant_ids=relevant, unanalysed_ids=queued_ids)
        return {"merged_analysis": merged, "run_notes": notes}

    analysed = list(items)
    unanalysed = [pid for pid in queued_ids if pid not in items]
    relevant = [pid for pid, item in items.items() if item.relevant]
    if failed_ids:
        notes.append(
            f"{len(failed_ids)} postings could not be analysed because the language model "
            "failed on them, so they are left out of the figures."
        )
    missing = len(unanalysed) - len(failed_ids)
    if missing > 0:
        notes.append(f"The language model skipped {missing} postings, so they are left out.")

    raw_skills = {pid: items[pid].skills for pid in relevant}
    merges, merge_notes = await merge_variants(runtime.context.models, unknown_keys(raw_skills))
    notes.extend(merge_notes)

    seniority: dict[str, str] = {}
    work_mode: dict[str, str] = {}
    periods: dict[str, str] = {}
    for pid in relevant:
        item = items[pid]
        if item.seniority and item.seniority != "any":
            seniority[pid] = item.seniority
        if item.work_mode and item.work_mode != "any":
            work_mode[pid] = item.work_mode
        if item.salary_period:
            periods[pid] = item.salary_period

    merged = MergedAnalysis(
        relevant_ids=relevant,
        analysed_ids=analysed,
        unanalysed_ids=unanalysed,
        skills_by_posting=canonical_skills(raw_skills, merges),
        seniority_by_posting=seniority,
        work_mode_by_posting=work_mode,
        salary_period_by_posting=periods,
    )
    return {"merged_analysis": merged, "run_notes": notes}
