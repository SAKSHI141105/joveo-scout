"""Skill canonicalization and counting."""

from __future__ import annotations

import pytest

from scout.analysis.skills import (
    apply_merge_groups,
    canonical_skills,
    count_skills,
    key,
    unknown_keys,
)
from scout.domain.analysis import SkillGroup


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("  PostgreSQL ", "postgresql"),
        ("Power   BI", "power bi"),
        ("C++", "c++"),
        ("C#", "c#"),
        (".NET", ".net"),
        ("Node.js.", "node.js"),
        ("- SQL,", "sql"),
        ("(Tableau)", "tableau"),
        ("• Excel", "excel"),
        ("   ", ""),
    ],
)
def test_key(raw: str, expected: str) -> None:
    assert key(raw) == expected


def test_postgres_spellings_merge() -> None:
    out = canonical_skills({"a": ["Postgres"], "b": ["PostgreSQL"], "c": ["psql"]})
    assert out == {"a": ["PostgreSQL"], "b": ["PostgreSQL"], "c": ["PostgreSQL"]}


def test_repeat_in_one_posting_counts_once() -> None:
    out = canonical_skills({"a": ["SQL", "sql", "Postgres", "PostgreSQL", "SQL."]})
    assert out == {"a": ["SQL", "PostgreSQL"]}
    items = count_skills(out)
    assert [(i.name, i.count) for i in items] == [("PostgreSQL", 1), ("SQL", 1)]


def test_punctuated_names_keep_their_identity() -> None:
    out = canonical_skills({"a": ["C++", "C#", ".NET", "C", "dotnet", "cpp"]})
    assert out == {"a": ["C++", "C#", ".NET", "C"]}


def test_unknown_skill_uses_most_common_spelling() -> None:
    out = canonical_skills({"a": ["looker studio"], "b": ["Looker Studio"], "c": ["Looker Studio"]})
    assert {name for names in out.values() for name in names} == {"Looker Studio"}


def test_empty_lists() -> None:
    assert canonical_skills({}) == {}
    assert canonical_skills({"a": [], "b": ["", "  "]}) == {"a": [], "b": []}
    assert count_skills({}) == []


def test_count_shares_and_evidence() -> None:
    by_posting = canonical_skills(
        {"a": ["SQL", "Excel"], "b": ["sql", "Tableau"], "c": ["Excel", "SQL"], "d": []}
    )
    items = count_skills(by_posting)
    assert [(i.name, i.count, i.share) for i in items] == [
        ("SQL", 3, 0.75),
        ("Excel", 2, 0.5),
        ("Tableau", 1, 0.25),
    ]
    assert items[0].evidence_ids == ["a", "b", "c"]


def test_ordering_is_stable_regardless_of_input_order() -> None:
    one = count_skills({"a": ["Zeta", "Alpha"], "b": ["Beta"]})
    two = count_skills({"b": ["Beta"], "a": ["Alpha", "Zeta"]})
    assert [i.name for i in one] == [i.name for i in two] == ["Alpha", "Beta", "Zeta"]


def test_top_limits_the_list() -> None:
    items = count_skills({"a": ["SQL", "Excel", "Python"]}, top=2)
    assert len(items) == 2


def test_unknown_keys_skip_aliases() -> None:
    raw = {"a": ["SQL", "Looker Studio", "looker studio"], "b": ["Metabase"]}
    assert unknown_keys(raw) == ["looker studio", "metabase"]


def test_merge_groups_only_use_strings_we_sent() -> None:
    allowed = ["google data studio", "looker studio", "metabase"]
    groups = [
        SkillGroup(canonical="Looker Studio", variants=["Looker Studio", "Google Data Studio"]),
        # Invented variant and canonical: ignored.
        SkillGroup(canonical="Superset", variants=["Superset", "Metabase"]),
        # Canonical not among its own variants: ignored.
        SkillGroup(canonical="BI tools", variants=["Metabase", "Looker Studio"]),
    ]
    merges = apply_merge_groups(groups, allowed)
    assert merges == {"looker studio": "Looker Studio", "google data studio": "Looker Studio"}

    out = canonical_skills(
        {"a": ["Google Data Studio"], "b": ["looker studio", "Metabase"]}, merges
    )
    assert out == {"a": ["Looker Studio"], "b": ["Looker Studio", "Metabase"]}


def test_merge_first_group_wins() -> None:
    groups = [
        SkillGroup(canonical="A1", variants=["A1", "A2"]),
        SkillGroup(canonical="A3", variants=["A3", "A2"]),
    ]
    assert apply_merge_groups(groups, ["a1", "a2", "a3"]) == {
        "a1": "A1",
        "a2": "A1",
        "a3": "A3",
    }


def test_hyphen_space_and_case_variants_merge_without_a_model() -> None:
    out = canonical_skills(
        {
            "a": ["Full Stack", "Machine-Learning"],
            "b": ["full-stack"],
            "c": ["fullstack", "Data_Visualization"],
            "d": ["Full Stack"],
        }
    )
    assert out == {
        "a": ["Full Stack", "Machine learning"],
        "b": ["Full Stack"],
        "c": ["Full Stack", "Data visualization"],
        "d": ["Full Stack"],
    }
    assert unknown_keys({"a": ["Full Stack", "full-stack", "CI-CD"]}) == [
        "full stack",
        "full-stack",
    ]


def test_symbols_keep_their_identity_under_loose_matching() -> None:
    out = canonical_skills({"a": ["C++", "C#", "C", ".NET", "Node.js"]})
    assert out["a"] == ["C++", "C#", "C", ".NET", "Node.js"]
