"""Skill canonicalization and counting.

The LLM extracts skills as written. Code turns spellings into one name per skill,
counts each skill at most once per posting, and orders the result stably.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping

from scout.domain.analysis import CountItem, SkillGroup

# Normalized spelling -> display name. Keys are written as ``key()`` would produce them.
ALIASES: dict[str, str] = {
    # Data and analytics
    "sql": "SQL",
    "python": "Python",
    "r": "R",
    "excel": "Excel",
    "ms excel": "Excel",
    "microsoft excel": "Excel",
    "advanced excel": "Excel",
    "vba": "VBA",
    "excel vba": "VBA",
    "power bi": "Power BI",
    "powerbi": "Power BI",
    "microsoft power bi": "Power BI",
    "tableau": "Tableau",
    "looker": "Looker",
    "statistics": "Statistics",
    "statistical analysis": "Statistics",
    "data visualization": "Data visualization",
    "data visualisation": "Data visualization",
    "etl": "ETL",
    "pandas": "pandas",
    "numpy": "NumPy",
    "scikit-learn": "scikit-learn",
    "sklearn": "scikit-learn",
    "tensorflow": "TensorFlow",
    "pytorch": "PyTorch",
    "machine learning": "Machine learning",
    "ml": "Machine learning",
    "deep learning": "Deep learning",
    "nlp": "NLP",
    "natural language processing": "NLP",
    "spark": "Apache Spark",
    "apache spark": "Apache Spark",
    "pyspark": "PySpark",
    "hadoop": "Hadoop",
    "airflow": "Apache Airflow",
    "apache airflow": "Apache Airflow",
    "dbt": "dbt",
    "snowflake": "Snowflake",
    "bigquery": "BigQuery",
    "google bigquery": "BigQuery",
    # Databases
    "postgres": "PostgreSQL",
    "postgresql": "PostgreSQL",
    "psql": "PostgreSQL",
    "mysql": "MySQL",
    "mongodb": "MongoDB",
    "mongo": "MongoDB",
    "nosql": "NoSQL",
    # Languages and frameworks
    "javascript": "JavaScript",
    "js": "JavaScript",
    "typescript": "TypeScript",
    "ts": "TypeScript",
    "node.js": "Node.js",
    "nodejs": "Node.js",
    "node": "Node.js",
    "react": "React",
    "react.js": "React",
    "reactjs": "React",
    "java": "Java",
    "c++": "C++",
    "cpp": "C++",
    "c#": "C#",
    "csharp": "C#",
    "c sharp": "C#",
    ".net": ".NET",
    "dotnet": ".NET",
    "asp.net": "ASP.NET",
    "go": "Go",
    "golang": "Go",
    "html": "HTML",
    "html5": "HTML",
    "css": "CSS",
    "css3": "CSS",
    "rest": "REST APIs",
    "rest api": "REST APIs",
    "rest apis": "REST APIs",
    "restful apis": "REST APIs",
    "graphql": "GraphQL",
    "matlab": "MATLAB",
    # Cloud and DevOps
    "aws": "AWS",
    "amazon web services": "AWS",
    "gcp": "Google Cloud",
    "google cloud": "Google Cloud",
    "google cloud platform": "Google Cloud",
    "azure": "Azure",
    "microsoft azure": "Azure",
    "docker": "Docker",
    "kubernetes": "Kubernetes",
    "k8s": "Kubernetes",
    "terraform": "Terraform",
    "ci/cd": "CI/CD",
    "cicd": "CI/CD",
    "git": "Git",
    "linux": "Linux",
    "jenkins": "Jenkins",
    # Business tools and soft skills
    "jira": "Jira",
    "salesforce": "Salesforce",
    "sap": "SAP",
    "ms office": "Microsoft Office",
    "microsoft office": "Microsoft Office",
    "powerpoint": "PowerPoint",
    "communication": "Communication",
    "communication skills": "Communication",
    "stakeholder management": "Stakeholder management",
    "autocad": "AutoCAD",
    "solidworks": "SolidWorks",
}

# Strip wrapping punctuation but keep what belongs to a name: "C++", "C#", ".NET", "Node.js".
_EDGE = re.compile(r"^[\s\-•*'\"(\[{,;:]+|[\s\-*'\")\]},;:.!?]+$")
_SPACES = re.compile(r"\s+")


def key(raw: str) -> str:
    """Normalized spelling used for matching: lowercase, trimmed, single spaces."""
    text = _SPACES.sub(" ", raw).strip()
    text = _EDGE.sub("", text)
    return text.lower()


_SEPARATORS = re.compile(r"[\s\-_./]+")


def loose(k: str) -> str:
    """A key with spaces, hyphens, dots and slashes removed: "Full Stack" and "full-stack"
    both become "fullstack". Used only to group spellings, never shown."""
    return _SEPARATORS.sub("", k) or k


LOOSE_ALIASES: dict[str, str] = {loose(k): name for k, name in ALIASES.items()}


def alias_for(k: str) -> str | None:
    return ALIASES.get(k) or LOOSE_ALIASES.get(loose(k))


def display_names(raw_by_posting: Mapping[str, Iterable[str]]) -> dict[str, str]:
    """For keys with no alias, the most common spelling among the variants that differ only
    in case, spaces, hyphens or dots wins; ties go to the first seen. Keyed by ``key()``."""
    spellings: dict[str, Counter[str]] = {}
    keys_by_loose: dict[str, set[str]] = {}
    for raws in raw_by_posting.values():
        for raw in raws:
            k = key(raw)
            if k and alias_for(k) is None:
                cleaned = _EDGE.sub("", _SPACES.sub(" ", raw).strip())
                spellings.setdefault(loose(k), Counter())[cleaned] += 1
                keys_by_loose.setdefault(loose(k), set()).add(k)
    return {k: spellings[lk].most_common(1)[0][0] for lk, ks in keys_by_loose.items() for k in ks}


def canonical_skills(
    raw_by_posting: Mapping[str, Iterable[str]],
    merges: Mapping[str, str] | None = None,
) -> dict[str, list[str]]:
    """Each posting's skills as display names, unique within the posting, in first-seen order.

    ``merges`` maps a normalized key to a display name, from ``apply_merge_groups``.
    """
    raw_by_posting = {pid: list(raws) for pid, raws in raw_by_posting.items()}
    merges = merges or {}
    names = display_names(raw_by_posting)
    out: dict[str, list[str]] = {}
    for pid, raws in raw_by_posting.items():
        seen: dict[str, None] = {}
        for raw in raws:
            k = key(raw)
            if not k:
                continue
            name = alias_for(k) or merges.get(k) or names[k]
            seen.setdefault(name, None)
        out[pid] = list(seen)
    return out


def unknown_keys(raw_by_posting: Mapping[str, Iterable[str]]) -> list[str]:
    """Normalized spellings the alias map does not know, sorted. Input for the LLM merge."""
    found = {key(raw) for raws in raw_by_posting.values() for raw in raws}
    return sorted(k for k in found if k and alias_for(k) is None)


def apply_merge_groups(groups: Iterable[SkillGroup], allowed: Iterable[str]) -> dict[str, str]:
    """Turn LLM merge groups into a key -> display map, trusting only strings we sent.

    A group counts only if its canonical name is one of its own variants and at least two
    variants are in ``allowed``. A variant already placed by an earlier group stays there.
    """
    allowed_keys = {key(a) for a in allowed}
    merged: dict[str, str] = {}
    for group in groups:
        variants = [v for v in group.variants if key(v) in allowed_keys]
        variant_keys = {key(v) for v in variants}
        if len(variant_keys) < 2 or key(group.canonical) not in variant_keys:
            continue
        name = _EDGE.sub("", group.canonical.strip())
        for k in variant_keys:
            merged.setdefault(k, name)
    return merged


def count_skills(
    skills_by_posting: Mapping[str, Iterable[str]], top: int | None = None
) -> list[CountItem]:
    """How many postings ask for each skill, with the posting ids as evidence.

    Ordered by count, then name, so the same input always gives the same list.
    ``share`` is over every posting passed in, including ones that list no skills.
    """
    total = len(skills_by_posting)
    evidence: dict[str, list[str]] = {}
    for pid, names in skills_by_posting.items():
        for name in dict.fromkeys(names):
            evidence.setdefault(name, []).append(pid)
    items = [
        CountItem(name=name, count=len(ids), share=len(ids) / total, evidence_ids=ids)
        for name, ids in evidence.items()
    ]
    items.sort(key=lambda item: (-item.count, item.name.lower(), item.name))
    return items[:top] if top is not None else items
