"""Split postings into batches that fit the model's context budget.

Example: 450 postings, budget 12000 tokens, about 150 tokens each, cap 200.
batch_size = min(200, 12000 // 150) = 80, so 6 batches: five of 80 and one of 50.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TypeVar

T = TypeVar("T")

TOKENS_PER_POSTING = 150  # title + company + about 600 characters of snippet
MAX_BATCH = 200


def batch_size_for(token_budget: int, tokens_per_item: int = TOKENS_PER_POSTING) -> int:
    return max(1, min(MAX_BATCH, token_budget // tokens_per_item))


def make_batches(items: Sequence[T], size: int) -> list[list[T]]:
    if size < 1:
        raise ValueError("batch size must be at least 1")
    return [list(items[i : i + size]) for i in range(0, len(items), size)]
