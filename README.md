# Talent Market Scout Agent

A human-in-the-loop agent, built with LangGraph and LangChain, that turns a hiring request such as "Data Analyst, Bangalore" into an evidence-backed market brief: how many jobs are open, what they pay, which skills employers want, and how hard the role will be to hire.

> Status: planning complete, build not started. This README is a skeleton and fills in as features land.

## What it does

1. Reads a hiring request (role, location, optional seniority, work mode, currency).
2. If the request is ambiguous, pauses and asks 1 to 3 questions, then resumes on the same thread.
3. Plans a search and lets the model call a jobs search tool (Adzuna) to gather real postings.
4. Removes duplicates; if there are too few relevant postings, broadens the search, at most twice.
5. Analyses demand, pay and skills, in parallel batches when there are more than 200 postings.
6. Writes a structured brief (JSON and Markdown) where every number traces back to real postings.

## Architecture

See [docs/Architecture.md](docs/Architecture.md). Graph diagram: `docs/graph.mmd` (generated from code).

## Setup

Needs Python 3.11+ and [uv](https://docs.astral.sh/uv/) (free, open source).

```bash
cd backend
uv sync                      # creates .venv and installs everything from uv.lock
uv run pytest                # tests
uv run ruff check . && uv run ruff format --check . && uv run mypy   # lint and types
uv run pre-commit install --config ../.pre-commit-config.yaml       # git hooks
```

The git hooks block secrets, PDF files and em dashes before they reach a commit.

Running the agent itself comes in Phase 1:

```bash
cp .env.example .env        # add ADZUNA_APP_ID, ADZUNA_APP_KEY and one LLM key
cd backend && uv run python -m scout run "Data Analyst, Bangalore"
```

## Environment variables

See [.env.example](.env.example).

## Samples

`samples/clear-data-analyst-bangalore/` and `samples/ambiguous-engineer-texas/` (from real runs, added in Phase 3).

## Known limitations

Filled in from real runs. Expected so far:
- Adzuna returns description snippets, not full text, so skill counts reflect what is visible in snippets.
- The hiring outlook is based on demand signals only; there is no candidate supply data.

## Docs

- [Requirements trace](docs/REQUIREMENTS_TRACE.md)
- [PRD](docs/PRD.md)
- [Architecture](docs/Architecture.md)
- [Rules](docs/Rules.md)
- [Phases](docs/Phases.md)
- [Design](docs/Design.md)
- [Interview notes](docs/INTERVIEW_NOTES.md)
