# Phases

Status: draft for approval. Every feature goes through the approval gate in `Rules.md`. MUST features come first; extras start only when Phase 3 is tagged.

Progress key: `[ ]` not started, `[~]` built and awaiting approval, `[x]` approved and merged.

| Phase | Maps to PDF day | Tag | Outcome |
|---|---|---|---|
| 0. Foundations | Day 1 morning | | Repo, tooling, config, logging |
| 1. Skeleton end to end | Day 1 | `v0.1.0` | Graph, state, clarify pause, one real fetch through the tool |
| 2. Analysis and brief | Day 2 | `v0.2.0` | Retry loop, batched analysis, stats, structured brief, confidence |
| 3. Submittable core | Day 3 | `v0.3.0` | Edge cases, samples, README, write-up, demo script |
| 4. Extras | after `v0.3.0` | `v1.0.0` | API and UI, plan approval, deploy, memory |

Keys needed before Phase 1 ends: Adzuna, plus Gemini or Groq.

---

## Phase 0. Foundations

### F0.1 Repo skeleton and tooling `[x]`
- **Goal:** a backend package that installs, lints, type-checks and runs an empty test.
- **Files:** `backend/pyproject.toml`, `backend/src/scout/__init__.py`, `backend/tests/test_smoke.py`, `.pre-commit-config.yaml`, `.github/workflows/ci.yml`, `README.md`.
- **Acceptance:** `uv sync`, `uv run pytest`, `uv run ruff check .`, `uv run mypy src` all pass locally and in CI. Pre-commit blocks a fake key.
- **Verify:** `cd backend && uv sync && uv run pytest` shows `1 passed`.
- **Edge cases:** none.
- **Commit:** `chore: scaffold backend package and tooling`

### F0.2 Config and logging `[x]`
- **Goal:** typed settings from `.env`; JSON logs with `run_id` and `thread_id`.
- **Files:** `config.py`, `logging.py`, `tests/unit/test_config.py`.
- **Acceptance:** missing required key gives a clear startup error naming the variable; keys never appear in `repr` or logs.
- **Verify:** `uv run pytest tests/unit/test_config.py`.
- **Edge cases:** empty `.env`, unknown provider string.
- **Commit:** `feat(config): add typed settings and json logging`

---

## Phase 1. Skeleton end to end (Day 1)

### F1.1 Typed state and bare graph `[x]`
- **Goal:** `ScoutState`, domain models, every node as a stub, all edges including both conditional edges, compiled with MemorySaver.
- **Files:** `domain/models.py`, `graph/state.py`, `graph/routing.py`, `graph/builder.py`, `graph/nodes/*.py` (stubs), `tests/unit/test_routing.py`, `tests/unit/test_graph_compiles.py`.
- **Acceptance:** graph compiles; routing functions unit tested for every branch; Mermaid export written to `docs/graph.mmd`.
- **Verify:** `uv run pytest tests/unit/test_routing.py tests/unit/test_graph_compiles.py`, then open `docs/graph.mmd` in any Mermaid viewer.
- **Edge cases:** retry and clarify counters at their limits.
- **Commit:** `feat(graph): add typed state and bare graph`

### F1.2 LLM factory with structured calls `[x]`
- **Goal:** primary and fallback models from env via `init_chat_model`; `structured_call` with validation feedback and fallback.
- **Files:** `ports/llm.py`, `adapters/llm_factory.py`, `tests/unit/test_structured_retry.py`.
- **Acceptance:** with a fake model that returns bad JSON once, the call succeeds on retry; with two failures, the fallback is used; with all failing, `StructuredOutputError` is raised.
- **Verify:** `uv run pytest tests/unit/test_structured_retry.py`.
- **Edge cases:** provider 429, timeout, missing key for fallback.
- **Commit:** `feat(llm): add structured call with fallback`

### F1.3 Intake and clarity check `[x]`
- **Goal:** parse the request; decide clear or not; generate 1 to 3 questions.
- **Files:** `graph/nodes/intake.py`, `graph/nodes/clarify.py`, `graph/prompts/intake.md`, `graph/prompts/clarity.md`, `tests/unit/test_intake.py`.
- **Acceptance:** "Data Analyst, Bangalore" is clear with country `in`; "Engineer, Texas" is unclear with 2 questions; "Barista, Atlantis" flags an unsupported or unknown location.
- **Verify:** `uv run pytest tests/unit/test_intake.py` (recorded LLM responses), plus one live check: `uv run python -m scout parse "Engineer, Texas"`.
- **Edge cases:** empty input, role only, location only, unsupported country.
- **Commit:** `feat(graph): add intake and clarity check`

### F1.4 Clarify pause and resume with CLI `[x]`
- **Goal:** `ask_user` calls `interrupt()`; CLI shows questions and resumes with `Command(resume=...)`; SQLite checkpointer option.
- **Files:** `graph/nodes/clarify.py`, `graph/builder.py`, `cli.py`, `tests/integration/test_clarify_pause.py`.
- **Acceptance:** run pauses on "Engineer, Texas", resumes on the same `thread_id`, answers land in state; resume works from a fresh process with SQLite; vague answer triggers a second round, then an assumption.
- **Verify:** `uv run python -m scout run "Engineer, Texas"`, answer the questions, see the refined request printed. Then `uv run python -m scout resume <thread_id>` after killing the process mid-pause.
- **Edge cases:** vague answer, empty answer, duplicate resume.
- **Commit:** `feat(graph): add clarify interrupt and resume`

### F1.5 Adzuna adapter `[x]`
- **Goal:** `JobsProvider` port and Adzuna adapter with timeouts, backoff, budget and mapping to `Posting`.
- **Files:** `ports/jobs.py`, `adapters/adzuna.py`, `tests/unit/test_adzuna_adapter.py`, `tests/fixtures/adzuna/*.json` (recorded from one real call, keys stripped).
- **Acceptance:** maps fields including `salary_is_predicted`; retries 429 and 5xx with backoff; raises a typed error after 3 attempts; refuses calls past the budget.
- **Verify:** `uv run pytest tests/unit/test_adzuna_adapter.py`; live: `uv run python -m scout fetch "data analyst" Bangalore in` prints a count and 3 titles.
- **Edge cases:** 429 with `Retry-After`, timeout, malformed JSON, zero results.
- **Commit:** `feat(jobs): add adzuna adapter with retries`

### F1.6 Plan, jobs tool and fetch loop `[x]`
- **Goal:** `plan_search`, `search_jobs` `@tool` returning `Command`, `fetch_agent` with `bind_tools`, `ToolNode`, `route_after_fetch` guards.
- **Files:** `graph/nodes/plan.py`, `graph/tools.py`, `graph/nodes/fetch.py`, `graph/prompts/plan.md`, `graph/prompts/fetch.md`, `tests/integration/test_fetch_loop.py`.
- **Acceptance:** the model issues tool calls with its own arguments; postings accumulate in state; the model only sees summaries; loop stops at the call cap.
- **Verify:** `uv run python -m scout run "Data Analyst, Bangalore" --until fetch` shows the tool calls the model chose and the postings count.
- **Edge cases:** tool error mid-loop, budget exhausted, model never calls the tool.
- **Commit:** `feat(graph): add jobs tool and fetch loop`
- **Phase end:** tag `v0.1.0`.

---

## Phase 2. Analysis and brief (Day 2)

### F2.1 Dedupe, sufficiency and broaden loop `[x]`
- **Files:** `analysis/dedupe.py`, `graph/nodes/dedupe.py`, `graph/nodes/sufficiency.py`, `graph/nodes/broaden.py`, tests.
- **Acceptance:** duplicates removed by id and by normalized key; fewer than `MIN_RELEVANT_POSTINGS` triggers broaden at most twice; run notes say so when continuing short.
- **Verify:** `uv run pytest tests/unit/test_dedupe.py tests/integration/test_broaden_loop.py`; live: a niche request such as "Glassblower, Shimla".
- **Edge cases:** zero postings, all duplicates, broaden that finds nothing new.
- **Commit:** `feat(graph): add dedupe and broaden loop`

### F2.2 Salary normalization `[x]`
- **Files:** `analysis/salary.py`, `tests/unit/test_salary.py`.
- **Acceptance:** median and quartiles correct on hand-computed fixtures; predicted excluded; hourly and monthly converted; under 5 disclosed gives no band.
- **Verify:** `uv run pytest tests/unit/test_salary.py -v`.
- **Edge cases:** min only, max only, min greater than max, zero, absurd outliers.
- **Commit:** `feat(analysis): add salary normalization`

### F2.3 Skill canonicalization and counting `[x]`
- **Files:** `analysis/skills.py`, `tests/unit/test_skills.py`.
- **Acceptance:** "Postgres" and "PostgreSQL" merge; a skill repeated in one posting counts once; ordering is stable.
- **Verify:** `uv run pytest tests/unit/test_skills.py -v`.
- **Edge cases:** casing, punctuation (`C++`, `C#`, `.NET`), empty lists.
- **Commit:** `feat(analysis): add skill canonicalization`

### F2.4 Demand stats, confidence and outlook `[x]`
- **Files:** `analysis/stats.py`, `analysis/confidence.py`, `analysis/outlook.py`, tests.
- **Acceptance:** each threshold boundary unit tested; outlook returns exactly one label; every stat carries evidence ids.
- **Verify:** `uv run pytest tests/unit/test_stats.py tests/unit/test_confidence.py tests/unit/test_outlook.py -v`.
- **Edge cases:** one employer posting everything, n exactly 10 and 30, no dates.
- **Commit:** `feat(analysis): add stats, confidence and outlook`

### F2.5 Batched analysis with Send and merge `[x]`
- **Files:** `analysis/batching.py`, `graph/nodes/analyse.py`, `graph/nodes/merge.py`, `graph/prompts/analyse.md`, `graph/prompts/merge_skills.md`, tests.
- **Acceptance:** 250 postings produce at least 2 batches run through Send; merged results equal the single-batch result on the same recorded LLM outputs; a failed batch is noted and skipped.
- **Verify:** `uv run pytest tests/unit/test_batching.py tests/integration/test_analysis.py`.
- **Edge cases:** batch too large for the model (split once), prompt injection text inside a posting.
- **Commit:** `feat(graph): add batched analysis with send`

### F2.6 Structured brief, validation and Markdown `[x]`
- **Files:** `domain/brief.py`, `graph/nodes/brief.py`, `graph/nodes/finalize.py`, `render/markdown.py`, `graph/prompts/brief.md`, tests.
- **Acceptance:** brief validates; summary is 2 to 3 sentences; digits outside placeholders are rejected and regenerated once, then the safe template is used; Markdown has all five sections.
- **Verify:** `uv run python -m scout run "Data Analyst, Bangalore"` writes `out/<thread_id>/brief.json` and `brief.md`; check each number against `out/<thread_id>/postings.json`.
- **Edge cases:** zero postings brief, no salary band, fallback model used.
- **Commit:** `feat(brief): add structured brief and markdown`
- **Phase end:** tag `v0.2.0`.

---

## Phase 3. Submittable core (Day 3)

### F3.1 Edge-case hardening sweep `[~]` (script and request set ready; the live run needs API keys)
- **Goal:** run the 20-request smoke set; fix anything that crashes or reads badly.
- **Files:** `tests/smoke/requests.txt`, `scripts/smoke.py`, fixes as needed.
- **Verify:** `uv run python scripts/smoke.py` prints 20 completed runs and 0 errors.
- **Commit:** `fix: harden edge cases from smoke run`

### F3.2 Real sample runs `[ ]`
- **Files:** `samples/clear-data-analyst-bangalore/*`, `samples/ambiguous-engineer-texas/*`.
- **Acceptance:** produced by real runs; clear one has no questions; ambiguous one has questions and answers.
- **Verify:** open both `brief.md` files; `questions.json` exists for both (empty list for the clear one).
- **Commit:** `docs(samples): add two real sample runs`

### F3.3 README `[x]`
- **Acceptance:** what it does, diagram, setup, run, env vars, sample commands, known limitations; a fresh clone works by following it.
- **Commit:** `docs: write readme`

### F3.4 Write-up and demo script `[x]`
- **Files:** `docs/WRITEUP.md` (1 page), `docs/DEMO_SCRIPT.md` (2 to 3 minutes).
- **Commit:** `docs: add write-up and demo script`
- **Phase end:** tag `v0.3.0`. This version is submittable on its own.

---

## Phase 4. Extras (in value order, each time-boxed)

### E1 FastAPI endpoints with SSE `[x]`
- **Files:** `api/app.py` (app and routes in one small file), `api/sse.py`, `tests/integration/test_api.py`.
- **Acceptance:** start, stream, interrupt event, resume, brief, 409 on double resume, heartbeat.
- **Verify:** `uv run uvicorn --factory scout.api.app:app_factory` then `curl -N -X POST localhost:8000/api/runs -H 'content-type: application/json' -d '{"request":"Engineer, Texas"}'`.
- **Commit:** `feat(api): add run endpoints with sse`

### E2 Next.js UI with pause handling `[x]`
- **Files:** `frontend/*`.
- **Acceptance:** progress timeline, question card, brief view with confidence badges, outlook pill, evidence drawer, run notes, error and empty states; keyboard accessible.
- **Verify:** `docker compose up`, open `http://localhost:3000`, run "Engineer, Texas", answer, read the brief, click a number.
- **Built:** Next.js 16 App Router and Tailwind 4, with small hand-written components instead of shadcn/ui, to keep dependencies to Next, React and Tailwind. The brief JSON gained `figures` (headline numbers with their evidence) for the stat tiles. Tests cover the SSE parser, the run reducer and display helpers. Checked against the real API with scripted models; a browser check waits for the first live run, since this build machine has no browser.
- **Commit:** `feat(ui): add scout ui with pause handling`

### E3 Plan approval pause `[x]`
- **Acceptance:** with approval on, the run pauses after planning; approve or edit; edits are validated.
- **Built:** approve, edit or cancel. A bad edit is shown again with the reason, up to 3 times, then the last plan is used with a run note. The country cannot be edited. CLI flag `--approve-plan`; API field `require_plan_approval`.
- **Commit:** `feat(graph): add plan approval interrupt`

### E4 Deploy `[~]`
- **Acceptance:** Vercel frontend and Render backend live; README lists the link and free-tier limits (Render sleeps after inactivity, so the first request is slow; disk is temporary, so threads reset on restart).
- **Built:** `backend/Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml`, `render.yaml`, and the README steps. Both images were built and started locally. The live deploy needs Sakshi's Render and Vercel sign-up and her keys, so the link goes in the README after that.
- **Commit:** `chore(deploy): add render and vercel config`

### E5 Long-term memory with Store (bonus) `[x]`
- **Acceptance:** stating "salaries in USD" once is remembered for that `user_id` in the next run; a preferences endpoint shows it.
- **Built:** `graph/memory.py`, a SQLite store in its own file (`STORE_PATH`), CLI `--user`, `GET` and `PUT /api/users/{user_id}/preferences`. Anonymous runs never read or write memory.
- **Commit:** `feat(memory): remember currency preference`

### E6 Currency conversion `[x]`
- **Acceptance:** preferred currency differs from postings currency, converted with a dated ECB rate, stated in assumptions; failure keeps native currency with a note.
- **Built:** `ports/fx.py`, `adapters/fx_frankfurter.py` (one call per run at most, cached, one retry), conversion in `compute_stats`. `FX_ENABLED=false` turns it off. The live call is checked on the first real run, since this build machine cannot reach Frankfurter.
- **Commit:** `feat(salary): add currency conversion`

- **Phase end:** tag `v1.0.0`.

Send fan-out (R4) and retry with fallback model (R5) are built inside Phases 1 and 2, so they are already integrated before extras start.

### E7 Ad quality and job seeker checks `[x]`

- Rule-based seeker stats with posting ids (`analysis/seeker.py`), in the brief JSON, the Markdown and the web app.
- Skills gap check in the browser, light and dark themes, CSS 3D hero, spotlight cards and count-up numbers, with reduced motion respected.
- Tests: `tests/unit/test_seeker.py`, `tests/integration/test_demo.py`, `frontend/tests/skills-gap.test.ts`.
