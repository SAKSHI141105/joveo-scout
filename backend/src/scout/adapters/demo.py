"""Demo mode: made-up postings and rule-based answers, so the app can be tried with no keys.

Nothing here is real market data. Every brief from a demo run says so at the top, and the
CLI refuses to save a demo run into samples/. The rest of the graph runs exactly as usual:
the clarifying questions, plan approval, dedupe, batching, statistics and checks are real.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.runnables import RunnableLambda

from scout.domain.models import JobPage, JobQuery, Posting
from scout.ports.llm import StructuredOutputError, StructuredResult

DEMO_NOTE = (
    "Demo mode: these postings are made up by the app so you can try it without API keys. "
    "They are not real job market data."
)
DEMO_MODEL = "demo rules (no language model)"

PLACES: dict[str, str] = {
    "bangalore": "in", "bengaluru": "in", "mumbai": "in", "delhi": "in", "pune": "in",
    "hyderabad": "in", "chennai": "in", "india": "in",
    "texas": "us", "austin": "us", "dallas": "us", "houston": "us", "new york": "us",
    "california": "us", "san francisco": "us", "seattle": "us", "us": "us", "usa": "us",
    "london": "gb", "manchester": "gb", "uk": "gb",
    "berlin": "de", "sydney": "au", "toronto": "ca",
}  # fmt: skip
REGIONS: dict[str, list[str]] = {
    "texas": ["Austin", "Dallas", "Houston"],
    "california": ["San Francisco", "Los Angeles", "San Diego"],
    "india": ["Bangalore", "Mumbai", "Hyderabad"],
    "uk": ["London", "Manchester", "Edinburgh"],
    "usa": ["New York", "Austin", "Seattle"],
    "us": ["New York", "Austin", "Seattle"],
}
GENERIC_ROLES: dict[str, list[str]] = {
    "engineer": ["Software Engineer", "Data Engineer", "Mechanical Engineer", "Civil Engineer"],
    "developer": ["Frontend Developer", "Backend Developer", "Mobile Developer"],
    "analyst": ["Data Analyst", "Business Analyst", "Financial Analyst"],
    "designer": ["Product Designer", "Graphic Designer", "UX Designer"],
    "manager": ["Product Manager", "Project Manager", "Engineering Manager"],
}
SKILLS: list[tuple[tuple[str, ...], list[str]]] = [
    (("data", "analyst", "analytics"), ["SQL", "Python", "Excel", "Power BI", "Tableau"]),
    (("software", "developer", "backend"), ["Python", "Java", "AWS", "Docker", "React"]),
    (("mechanical", "civil"), ["AutoCAD", "SolidWorks", "Project management", "MATLAB"]),
    (("design",), ["Figma", "User research", "Prototyping", "Adobe XD"]),
    (("manager", "product"), ["Roadmapping", "Stakeholder management", "Agile", "SQL"]),
]
DEFAULT_SKILLS = ["Communication", "Excel", "Project management", "Teamwork"]
PAY: dict[str, tuple[float, str]] = {
    "in": (900_000, "INR"), "us": (95_000, "USD"), "gb": (45_000, "GBP"),
    "de": (55_000, "EUR"), "au": (100_000, "AUD"), "ca": (85_000, "CAD"),
}  # fmt: skip
POSTINGS_PER_TITLE = 60
OFF_ROLE = "Sales Executive"
ID_RE = re.compile(r'<posting id="demo:(\d+)">')


def country_of(location: str) -> str | None:
    text = location.lower()
    for name, code in sorted(PLACES.items(), key=lambda kv: -len(kv[0])):
        if re.search(rf"\b{re.escape(name)}\b", text):
            return code
    return None


def skills_for(role: str) -> list[str]:
    words = role.lower()
    for keys, skills in SKILLS:
        if any(k in words for k in keys):
            return skills
    return DEFAULT_SKILLS


def _seed(text: str) -> int:
    return int(hashlib.sha256(text.lower().encode()).hexdigest()[:6], 16)


def _payload(messages: Sequence[Any], tag: str) -> Any:
    content = str(messages[-1].content)
    match = re.search(rf"<{tag}>(.*)</{tag}>", content, re.S)
    if match is None:
        raise StructuredOutputError(f"demo rules could not read the {tag}")
    return match.group(1) if tag == "request" else json.loads(match.group(1))


class DemoModels:
    """Answers each step with simple fixed rules instead of a language model.

    `delay_seconds` pauses each step, to preview the waiting screen as a slow free model would.
    """

    def __init__(self, delay_seconds: float = 0.0) -> None:
        self.delay_seconds = max(0.0, delay_seconds)

    async def _pause(self) -> None:
        if self.delay_seconds:
            await asyncio.sleep(self.delay_seconds)

    async def structured(self, schema: Any, messages: Sequence[Any], *, task: str) -> Any:
        await self._pause()
        handler = getattr(self, f"_{task}", None)
        if handler is None:  # broaden and brief use the graph's own plain fallbacks
            raise StructuredOutputError(f"demo mode has no rule for {task}")
        value = schema.model_validate(handler(messages))
        return StructuredResult(value=value, model=DEMO_MODEL, attempts=1)

    def _intake(self, messages: Sequence[Any]) -> dict[str, Any]:
        raw = str(_payload(messages, "request"))
        role, _, location = raw.partition(",")
        location = location.strip()
        return {"role": role.strip(), "location": location, "country_code": country_of(location)}

    def _clarity(self, messages: Sequence[Any]) -> dict[str, Any]:
        data = _payload(messages, "input")
        parsed = dict(data["parsed_request"])
        answers = {qa["question"]: qa["answer"] for qa in data.get("answers_so_far") or []}
        questions = []
        generic = GENERIC_ROLES.get(parsed["role"].strip().lower())
        if generic:
            text = f"Which kind of {parsed['role'].strip().lower()} do you mean?"
            if text in answers:
                parsed["role"] = answers[text]
            else:
                questions.append({"id": "q1", "text": text, "options": generic})
        cities = REGIONS.get(parsed["location"].strip().lower())
        if cities:
            text = f"Where in {parsed['location'].strip()} should I look?"
            anywhere = f"Anywhere in {parsed['location'].strip()}"
            if text in answers:
                if answers[text] != anywhere:
                    parsed["location"] = answers[text]
            else:
                questions.append({"id": "q2", "text": text, "options": [*cities, anywhere]})
        if questions and not answers:
            return {
                "clear": False,
                "ambiguities": ["The role or the place could mean several things."],
                "questions": questions,
                "refined": parsed,
            }
        return {"clear": True, "refined": parsed}

    def _plan(self, messages: Sequence[Any]) -> dict[str, Any]:
        parsed = _payload(messages, "input")["parsed_request"]
        role = parsed["role"]
        return {
            "title_variants": [role, f"Senior {role}", f"Junior {role}"],
            "location": parsed["location"],
            "country_code": parsed.get("country_code") or "",
            "target_postings": 120,
        }

    def _analyse(self, messages: Sequence[Any]) -> dict[str, Any]:
        content = str(messages[-1].content)
        role = content.split("\n", 1)[0].removeprefix("Requested role:").strip()
        skills = skills_for(role)
        items = []
        for raw in ID_RE.findall(content):
            i = int(raw)
            relevant = i % 8 != 7
            items.append(
                {
                    "posting_id": f"demo:{i}",
                    "relevant": relevant,
                    "skills": [skills[(i + k) % len(skills)] for k in range(1 + i % 3)]
                    if relevant
                    else ["Cold calling"],
                    "seniority": ["junior", "mid", "senior"][i % 3] if i % 2 == 0 else None,
                    "work_mode": ["onsite", "hybrid", "remote"][i % 3] if i % 4 else None,
                }
            )
        return {"items": items}

    def _merge_skills(self, messages: Sequence[Any]) -> dict[str, Any]:
        return {"groups": []}

    def with_tools(self, tools: Sequence[Any]) -> Any:
        async def turn(history: list[Any]) -> AIMessage:
            await self._pause()
            if any(isinstance(m, ToolMessage) for m in history):
                return AIMessage(content="I have enough postings.")
            plan_text = next(
                str(m.content) for m in reversed(history) if isinstance(m, HumanMessage)
            )
            plan = json.loads(re.search(r"<plan>(.*)</plan>", plan_text, re.S).group(1))["plan"]  # type: ignore[union-attr]
            calls: list[Any] = [
                {
                    "name": "search_jobs",
                    "args": {"what": title, "where": plan["location"]},
                    "id": f"demo_{n}",
                    "type": "tool_call",
                }
                for n, title in enumerate(plan["title_variants"])
            ]
            return AIMessage(content="", tool_calls=calls)

        return RunnableLambda(lambda m: None, afunc=turn)


# Demo ad text that exercises the job-seeker checks. Still clearly made up.
EXPERIENCE_TEXT = [
    "",
    " Freshers welcome, 0-1 years.",
    " Needs 2+ years of experience.",
    " 5+ years in the field.",
    "",
    " 3-4 years.",
]
RED_FLAG_TEXT = " Apply on WhatsApp, registration fee applies."


def demo_snippet(skills: list[str], i: int) -> str:
    text = f"Made-up demo posting. Skills: {', '.join(skills[: 2 + i % 3])}."
    text += EXPERIENCE_TEXT[i % len(EXPERIENCE_TEXT)]
    if i % 23 == 11:
        text += RED_FLAG_TEXT
    return text


class DemoJobs:
    """Made-up postings, the same every time for the same search."""

    name = "demo"

    def supports_country(self, country: str) -> bool:
        return True

    async def search(self, query: JobQuery) -> JobPage:
        if query.page > 1:
            return JobPage(postings=[], total_available=POSTINGS_PER_TITLE)
        base, currency = PAY.get(query.country.lower(), (50_000, "EUR"))
        start = _seed(f"{query.what}|{query.where}") % 10_000 * 100
        skills = skills_for(query.what)
        now = datetime.now(UTC)
        postings = []
        for n in range(POSTINGS_PER_TITLE):
            i = start + n
            off_role = i % 8 == 7
            low = base * (0.8 + (i % 9) * 0.06) if i % 3 != 2 else None
            postings.append(
                Posting(
                    id=f"demo:{i}",
                    title=OFF_ROLE if off_role else query.what,
                    company=f"Demo Employer {i % 997}",
                    location=query.where,
                    created_at=now - timedelta(days=i % 40),
                    snippet=demo_snippet(skills, i),
                    salary_min=round(low, -3) if low else None,
                    salary_max=round(low * 1.3, -3) if low else None,
                    salary_is_predicted=low is not None and i % 7 == 0,
                    currency=currency,
                    contract_time="full_time",
                    query=query.what,
                )
            )
        return JobPage(postings=postings, total_available=POSTINGS_PER_TITLE)
