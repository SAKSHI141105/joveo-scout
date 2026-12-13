"""Remove duplicate postings, and a cheap title check used only to decide whether to broaden.

Two postings are duplicates when they share a provider id, or when title, company and
location match after normalising (lowercase, no punctuation, no seniority words). The same
ad is often reposted with a new id, so the second key matters. The first one seen wins.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from scout.domain.models import Posting

SENIORITY_WORDS = frozenset(
    {
        "senior", "sr", "junior", "jr", "lead", "principal", "staff", "head", "chief",
        "intern", "trainee", "entry", "level", "mid", "i", "ii", "iii", "iv",
    }
)  # fmt: skip
_NON_WORD = re.compile(r"[^a-z0-9+#.]+")


def normalise(text: str | None, drop_seniority: bool = True) -> str:
    words = _NON_WORD.sub(" ", (text or "").lower()).split()
    words = [w.strip(".") for w in words]
    if drop_seniority:
        words = [w for w in words if w not in SENIORITY_WORDS]
    return " ".join(w for w in words if w)


def posting_key(p: Posting) -> str:
    return f"{normalise(p.title)}|{normalise(p.company, False)}|{normalise(p.location, False)}"


@dataclass
class DedupeResult:
    unique: list[Posting]
    duplicate_ids: int  # same provider id seen again (e.g. page overlap, repeated search)
    duplicate_content: int  # same title, company and location under a different id


def dedupe(postings: Iterable[Posting]) -> DedupeResult:
    seen_ids: set[str] = set()
    seen_keys: set[str] = set()
    unique: list[Posting] = []
    dup_ids = dup_content = 0
    for p in postings:
        if p.id in seen_ids:
            dup_ids += 1
            continue
        seen_ids.add(p.id)
        if not normalise(p.company, False):  # without a company, a title match proves nothing
            unique.append(p)
            continue
        key = posting_key(p)
        if key in seen_keys:
            dup_content += 1
            continue
        seen_keys.add(key)
        unique.append(p)
    return DedupeResult(unique, dup_ids, dup_content)


def title_matches(title: str, variants: Sequence[str]) -> bool:
    """True when every word of some title variant appears in the posting title."""
    words = set(normalise(title).split())
    for variant in variants:
        needed = set(normalise(variant).split())
        if needed and needed <= words:
            return True
    return False


def prefilter_ids(postings: Sequence[Posting], variants: Sequence[str]) -> list[str]:
    return [p.id for p in postings if title_matches(p.title, variants)]
