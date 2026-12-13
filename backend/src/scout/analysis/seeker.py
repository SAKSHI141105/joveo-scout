"""Signals for job seekers, read from the postings with plain rules. No LLM, no I/O.

Students and freshers keep running into the same problems: "entry level" ads that ask for
years of experience, old ads that may no longer be hiring, hidden pay, and scam ads that
ask for money. Each signal here is a count of real postings with their ids, so it can be
checked by opening the ads.

Adzuna returns a short extract of each ad, not the full text, so a posting that states its
experience needs further down the page is counted as "not stated". The counts are a floor.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping

from scout.domain.analysis import CountItem, SeekerStats
from scout.domain.models import Posting

# "3+ years", "2-4 yrs", "1 to 3 years", "minimum 2 years", "5 years of experience".
YEARS = re.compile(
    r"(?<![\d.])(\d{1,2})(?:\s*(?:-|to|\u2013)\s*(\d{1,2}))?\s*\+?\s*(?:years?|yrs?)\b",
    re.IGNORECASE,
)
FRESHER_WORDS = re.compile(
    r"\b(fresher|freshers|fresh graduates?|recent graduates?|new grads?|no experience"
    r"|no prior experience|entry[- ]level|graduate scheme|graduate programme|graduate program)\b",
    re.IGNORECASE,
)
ENTRY_TITLE = re.compile(
    r"\b(junior|jr\.?|entry[- ]level|entry|graduate|grad|fresher|trainee|intern|internship"
    r"|apprentice)\b",
    re.IGNORECASE,
)
ENTRY_SENIORITY = frozenset({"intern", "junior"})

# Phrases that job-scam warnings from portals and police advisories tell students to watch
# for. A match is a reason to check the ad, not proof of a scam.
RED_FLAGS: dict[str, re.Pattern[str]] = {
    "Asks for a fee or deposit": re.compile(
        r"\b(registration fee|joining fee|training fee|security deposit|refundable deposit"
        r"|processing fee|pay (?:a |the )?fee|pay to apply|kit fee)\b",
        re.IGNORECASE,
    ),
    "Contact only by WhatsApp or Telegram": re.compile(
        r"\b(whats\s?app|telegram)\b", re.IGNORECASE
    ),
    "Promises fast easy money": re.compile(
        r"\b(earn (?:up to )?\S+ (?:per|a|every) (?:day|week)|daily payout|instant joining"
        r"|no interview|guaranteed (?:income|job|placement)|work from home and earn)\b",
        re.IGNORECASE,
    ),
}

ENTRY_MAX_YEARS = 1  # an entry-level ad asking for more than this is a mismatch


def min_years(text: str) -> int | None:
    """Smallest number of years the text asks for, or None when it names none.

    A range counts by its lower end, because that is what a fresher compares against.
    Numbers above 30 are ignored, since they are not experience requirements.
    """
    found = [int(m.group(1)) for m in YEARS.finditer(text) if int(m.group(1)) <= 30]
    return min(found) if found else None


def is_entry_level(posting: Posting, seniority: str | None) -> bool:
    return (seniority or "") in ENTRY_SENIORITY or bool(ENTRY_TITLE.search(posting.title))


def red_flags(text: str) -> list[str]:
    return [name for name, pattern in RED_FLAGS.items() if pattern.search(text)]


def years_bucket(years: int) -> str:
    if years <= 1:
        return "0 to 1 years"
    if years <= 4:
        return "2 to 4 years"
    return "5 or more years"


def _items(groups: Mapping[str, list[str]], total: int, order: Iterable[str]) -> list[CountItem]:
    return [
        CountItem(
            name=name,
            count=len(groups[name]),
            share=len(groups[name]) / total,
            evidence_ids=groups[name],
        )
        for name in order
        if groups.get(name)
    ]


def seeker_stats(
    postings: list[Posting],
    seniority_by_posting: Mapping[str, str | None],
    stale_ids: list[str],
) -> SeekerStats:
    """Shares are over every relevant posting passed in."""
    total = len(postings)
    if not total:
        return SeekerStats()
    stated: dict[str, int] = {}
    fresher_ids: list[str] = []
    entry_ids: list[str] = []
    mismatch_ids: list[str] = []
    flag_groups: dict[str, list[str]] = {}
    for p in postings:
        text = f"{p.title}\n{p.snippet}"
        years = min_years(text)
        if years is not None:
            stated[p.id] = years
        entry = is_entry_level(p, seniority_by_posting.get(p.id))
        if entry:
            entry_ids.append(p.id)
            if years is not None and years > ENTRY_MAX_YEARS:
                mismatch_ids.append(p.id)
        if FRESHER_WORDS.search(text) or (years is not None and years == 0):
            fresher_ids.append(p.id)
        for flag in red_flags(text):
            flag_groups.setdefault(flag, []).append(p.id)
    buckets: dict[str, list[str]] = {}
    for pid, years in stated.items():
        buckets.setdefault(years_bucket(years), []).append(pid)
    flagged = sorted({pid for ids in flag_groups.values() for pid in ids})
    return SeekerStats(
        n_postings=total,
        n_years_stated=len(stated),
        experience=_items(buckets, total, ["0 to 1 years", "2 to 4 years", "5 or more years"]),
        fresher_ids=fresher_ids,
        fresher_share=len(fresher_ids) / total,
        entry_ids=entry_ids,
        entry_mismatch_ids=mismatch_ids,
        stale_ids=list(stale_ids),
        red_flags=_items(flag_groups, total, list(RED_FLAGS)),
        red_flag_ids=flagged,
    )
