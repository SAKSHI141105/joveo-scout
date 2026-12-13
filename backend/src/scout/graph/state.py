"""The graph's typed state.

Rule of thumb for reducers: a field gets one only when several writes must combine
(parallel batches, postings from many tool calls, history lists). Every other field is
simply overwritten by the last node that writes it. Field-by-field reasons are in
docs/Architecture.md section 4.
"""

from __future__ import annotations

import operator
from typing import Annotated, Literal, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages

from scout.domain.analysis import BatchResult, MarketStats, MergedAnalysis
from scout.domain.brief import BriefNarrative, MarketBrief
from scout.domain.models import ClarifyingQuestion, ParsedRequest, Posting, QAPair, SearchPlan


def merge_dicts(left: dict[str, int] | None, right: dict[str, int] | None) -> dict[str, int]:
    """Reducer for parallel tool calls that each report one query's total."""
    return {**(left or {}), **(right or {})}


class ScoutState(TypedDict, total=False):
    # Input
    raw_request: str
    user_id: str
    require_plan_approval: bool

    # Understanding the request
    parsed_request: ParsedRequest
    # The currency salaries are shown in when the user chose one, and where that came from.
    display_currency: str | None
    currency_source: Literal["request", "memory"] | None
    request_clear: bool
    ambiguities: list[str]
    clarification_questions: list[ClarifyingQuestion]
    clarification_answers: Annotated[list[QAPair], operator.add]
    clarify_rounds: int
    stop_reason: str | None

    # Planning and fetching
    search_plan: SearchPlan
    plan_approved: bool
    messages: Annotated[list[AnyMessage], add_messages]
    postings: Annotated[list[Posting], operator.add]
    fetch_calls: Annotated[int, operator.add]
    fetch_errors: Annotated[list[str], operator.add]
    searches: Annotated[list[str], operator.add]
    volume_by_query: Annotated[dict[str, int], merge_dicts]

    # Cleaning and the broaden loop
    deduped_postings: list[Posting]
    prefilter_relevant_ids: list[str]
    duplicates_removed: int
    retry_count: int
    broaden_history: Annotated[list[str], operator.add]
    # Written by sufficiency_check, read by route_after_sufficiency.
    sufficiency: Literal["enough", "broaden", "empty"]
    analysis_queue: list[Posting]
    batch_size: int

    # Analysis
    batch_results: Annotated[list[BatchResult], operator.add]
    merged_analysis: MergedAnalysis
    stats: MarketStats

    # Brief
    brief_draft: BriefNarrative | None
    brief_attempts: int
    brief_feedback: str | None
    brief_valid: bool
    brief: MarketBrief
    brief_markdown: str

    # Notes for the reader, from any node
    run_notes: Annotated[list[str], operator.add]
    assumptions: Annotated[list[str], operator.add]


class BatchInput(TypedDict):
    """What one parallel analyse_batch task receives through Send. Not the whole state."""

    batch_id: int
    total_batches: int
    role: str
    postings: list[Posting]
