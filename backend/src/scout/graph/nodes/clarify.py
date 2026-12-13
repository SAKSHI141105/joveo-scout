"""Pause the run and ask the user the clarifying questions (human in the loop).

How the pause works: `interrupt()` saves the run in the checkpointer and returns control to
the caller with the questions. When the caller resumes with `Command(resume=answers)` on the
same thread_id, LangGraph runs this node again from its first line, and this time
`interrupt()` returns the answers. So nothing with side effects may come before it.
"""

from __future__ import annotations

from typing import Any

from langgraph.runtime import Runtime
from langgraph.types import interrupt

from scout.domain.models import ClarifyingQuestion, QAPair
from scout.graph.deps import ScoutContext
from scout.graph.nodes import Update
from scout.graph.state import ScoutState

NO_ANSWER = "(no answer)"


def pair_answers(questions: list[ClarifyingQuestion], answers: Any) -> list[QAPair]:
    """Match answers to questions.

    Callers resume with {"answers": {question_id: answer}}. The wrapper matters: LangGraph
    reads a bare empty dict as "no resume value". A bare dict, a list in order or one string
    are accepted too.
    """
    if isinstance(answers, dict) and "answers" in answers:
        answers = answers["answers"]
    if isinstance(answers, str):
        answers = [answers]
    if isinstance(answers, list):
        answers = {q.id: a for q, a in zip(questions, answers, strict=False)}
    if not isinstance(answers, dict):
        answers = {}
    pairs = []
    for q in questions:
        raw = answers.get(q.id)
        text = str(raw).strip() if raw is not None else ""
        pairs.append(QAPair(question=q.text, answer=text or NO_ANSWER))
    return pairs


async def ask_user(state: ScoutState, *, runtime: Runtime[ScoutContext]) -> Update:
    questions = state.get("clarification_questions") or []
    rounds = state.get("clarify_rounds", 0)
    answers = interrupt(
        {
            "type": "clarify",
            "round": rounds + 1,
            "questions": [q.model_dump() for q in questions],
        }
    )
    return {
        "clarification_answers": pair_answers(questions, answers),
        "clarify_rounds": rounds + 1,
    }
