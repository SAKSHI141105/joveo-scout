<img src="frontend/public/Logo.png" alt="Talent Market Scout logo" width="72" />

# Talent Market Scout Agent

A human-in-the-loop agent, built with LangGraph and LangChain, that turns a hiring request such as "Data Analyst, Bangalore" into a market brief backed by real job postings: how many roles are open, what they pay, which skills employers ask for, and how hard the role will be to hire.

Every number in the brief is computed in Python from live postings and can be traced back to the postings behind it. The language model reads postings and writes the wording, but it is never allowed to type a number.

## What it does

1. **Understands the request.** Parses role, location, seniority, work mode and currency.
2. **Asks only when it must.** A clear request runs straight through. A vague one ("Engineer, Texas") pauses with 1 to 3 questions, then resumes on the same thread, even after a restart.
3. **Searches with a tool.** The model plans title variants and calls a `search_jobs` tool backed by the free Adzuna API. The tool returns a short summary to the model, while full postings go straight into state.
4. **Broadens when data is thin.** After removing duplicates, if fewer than 30 postings match, it widens titles and dates, then the location, at most twice, then carries on and says the results are directional.
5. **Analyses in parallel.** Postings are split into token-sized batches and read in parallel with LangGraph `Send`. Code then merges skill spellings and computes demand, pay, recency, confidence and the hiring outlook.
6. **Lets you check the plan.** Optionally pauses again to show the search plan, which you can approve, edit or cancel.
7. **Remembers and converts.** A currency you name is remembered for your next run, and salaries are converted with the day's ECB rate.
8. **Writes a checked brief.** Summary, insights with confidence tags and posting counts, recommendations, hiring outlook and run notes, as JSON and Markdown.
9. **Checks ad quality.** Rule-based counts, each with its postings: entry-level ads asking for two or more years, ads open to freshers, ads older than 30 days, how many state pay, and scam warning phrases such as a registration fee or WhatsApp-only contact. Useful for writing the client's ad, and for students deciding where to apply.

## How it works

```mermaid
graph TD
  START([start]) --> intake_parse --> clarity_check
  clarity_check -->|clear| plan_search
  clarity_check -->|vague| ask_user -->|answers| clarity_check
  clarity_check -->|cannot run| finalize
  plan_search -->|approval off| fetch_agent
  plan_search -->|approval on| approve_plan -->|approved or edited| fetch_agent
  approve_plan -->|cancelled| finalize
  fetch_agent -->|tool calls| tools --> fetch_agent
  fetch_agent -->|done| dedupe_and_filter --> sufficiency_check
  sufficiency_check -->|too few, retries left| broaden_search --> fetch_agent
  sufficiency_check ==>|Send per batch| analyse_batch --> merge_analysis
  merge_analysis --> compute_stats --> write_brief --> validate_brief
  validate_brief -->|rejected once| write_brief
  validate_brief --> finalize --> END([end])
```

The full diagram is generated from code into [docs/graph.mmd](docs/graph.mmd). Design decisions are in [docs/Architecture.md](docs/Architecture.md) and the one-page write-up is [docs/WRITEUP.md](docs/WRITEUP.md).

**The two decisions the agent makes**

- **Clarify or proceed** (`clarity_check`): the model judges ambiguity and drafts questions; code caps them at 3 per round and 2 rounds, then proceeds on stated assumptions.
- **Enough data or broaden** (`sufficiency_check`): pure code, based on title-matched postings and the search budget left.

**Why the numbers can be trusted**

- Salaries: predicted salaries are excluded, pay periods are converted to yearly figures and counted, and there is no band under 5 disclosed salaries.
- Confidence: High needs 30 or more postings and a consistent signal, Medium is 10 to 29, Low is under 10. All thresholds are settings.
- Wording: the model writes `{salary_median}`, not "₹9 lakh". A draft with a typed digit, an unknown placeholder or an invented title is rejected, regenerated once with the reason, then replaced by a plain template.

## Run it in your browser (GitHub Codespaces)

Nothing to install. The repo has a dev container that sets up Python, uv, Node and both apps.

1. On the repo page, go to Settings, then Secrets and variables, then Codespaces, and add `ADZUNA_APP_ID`, `ADZUNA_APP_KEY` and `GROQ_API_KEY` (`GOOGLE_API_KEY` only if you switch to Gemini). They reach the Codespace as environment variables, so no `.env` file is needed.
2. Press Code, then Codespaces, then Create codespace on main. The first start takes a few minutes.
3. In the terminal, run `bash .devcontainer/start.sh`. Open the Ports tab and press the globe icon next to port 3000 to open the web app. The web app passes `/api` calls to the API on port 8000, so only port 3000 needs opening.

No keys yet? Run `bash .devcontainer/start.sh --demo`, or `uv run python -m scout --demo run "Engineer, Texas"` from `backend/`. Demo mode uses made-up postings and fixed rules instead of a language model, so you can click through the questions, the plan and the brief. Every demo brief says it is demo data, and the CLI refuses to save a demo run in `samples/`.

## Setup

Needs Python 3.11 or newer and [uv](https://docs.astral.sh/uv/). Everything used is free and open source, and every API has a free tier with no card required.

```bash
git clone https://github.com/SAKSHI141105/joveo-scout.git
cd joveo-scout
cp .env.example .env
cd backend
uv sync
```

Then add three keys to `.env`:

| Variable | Where to get it |
|---|---|
| `ADZUNA_APP_ID`, `ADZUNA_APP_KEY` | Free account at developer.adzuna.com |
| `GROQ_API_KEY` | Free key at console.groq.com, no card. It runs both models: gpt-oss-120b as primary and gpt-oss-20b as fallback |
| `GOOGLE_API_KEY` | Optional. Only if you set `LLM_PRIMARY` to a Gemini model. Some Google projects get a 403 saying the free tier is unavailable |

Check the Adzuna keys with one search:

```bash
uv run python -m scout fetch "data analyst" "Bangalore" in
```

## Run it

```bash
uv run python -m scout run "Data Analyst, Bangalore"
uv run python -m scout run "Engineer, Texas"          # asks questions first
uv run python -m scout parse "Engineer, Texas"        # only parse and judge the request
uv run python -m scout resume <thread_id>             # pick up a paused run
uv run python -m scout run "Nurse, Leeds" --out ../my-brief   # choose the output folder
uv run python -m scout run "Nurse, Leeds" --approve-plan      # check the search plan first
uv run python -m scout run "Data Analyst, Bangalore, salaries in USD" --user sakshi   # remembered next time
```

Answer a question with an option number or your own words. Press Ctrl+C at a question to stop, then `resume` later: the run is saved in `data/scout.sqlite`.

A finished run is saved in `out/<thread_id>/`:

- `brief.md` and `brief.json`: the brief.
- `questions.json`: the questions asked and the answers given.
- `postings.json`: the relevant postings, so any figure can be checked by its posting ids.

### As a web API

```bash
uv run uvicorn --factory scout.api.app:app_factory --port 8000
curl -N -X POST localhost:8000/api/runs -H 'content-type: application/json' \
  -d '{"request":"Engineer, Texas"}'
```

The run streams server-sent events: `run_started`, `node_finished`, `tool_call`, then `interrupt` (questions to answer) or `done` (the brief). Answer with `POST /api/runs/<thread_id>/resume` and a body like `{"resume": {"r1q1": "Software"}}`. Send `"require_plan_approval": true` to pause at the search plan too, then resume with `{"resume": {"decision": "approve"}}`, `{"decision": "cancel"}` or `{"decision": "edit", "plan": {"title_variants": ["BI Analyst"], "max_days_old": 30}}`. Add `"user_id"` to a run and a currency it names is remembered; `GET` or `PUT /api/users/<user_id>/preferences` with `{"currency": "USD"}` reads or sets it. A resume with an empty body (`{}`) retries a run that failed part way, from its last saved step. `GET /api/runs/<thread_id>` gives the status, `GET /api/runs/<thread_id>/brief?format=md` the brief, and `GET /api/runs/<thread_id>/postings?ids=a,b` the postings behind a figure.

### In the browser

The web app lives in `frontend/` (Next.js and Tailwind). With the API running on port 8000:

```bash
cd frontend
cp .env.example .env.local     # NEXT_PUBLIC_API_URL=http://localhost:8000
npm install
npm run dev                    # open http://localhost:3000
```

Type a request, watch each step finish, answer the questions or check the search plan, then read the brief. Every headline number and every "Based on N postings" link opens the postings behind it. Downloads give the same JSON and Markdown as the command line.

The brief also has an ad quality and job seeker panel, and a skills gap check: paste your skills and it shows which of the most-asked skills you have and which to learn next. The comparison runs in the browser. A sun and moon button switches between light and dark themes, and motion effects turn off when the system asks for reduced motion.

## Samples

Both were produced by real runs against the live APIs:

- [samples/clear-data-analyst-bangalore](samples/clear-data-analyst-bangalore): a clear request, no questions asked.
- [samples/ambiguous-engineer-texas](samples/ambiguous-engineer-texas): a vague request, with the questions and answers.

[samples/README.md](samples/README.md) has the commands that produced them.

## Tests and checks

```bash
uv run pytest                                   # unit and integration tests, no network
uv run ruff check . && uv run ruff format --check . && uv run mypy
uv run python scripts/smoke.py --limit 5        # live smoke run over tests/smoke/requests.txt
```

Tests never call live APIs: they use hand-written fakes and labelled synthetic fixtures. Git hooks (`uv run pre-commit install --config ../.pre-commit-config.yaml`) block secrets, PDF files and em dashes before a commit.

## Configuration

All settings are in [.env.example](.env.example) with their defaults. The ones you are most likely to change:

| Variable | Default | What it does |
|---|---|---|
| `LLM_PRIMARY` / `LLM_FALLBACK` | `groq:openai/gpt-oss-120b` / `groq:openai/gpt-oss-20b` | Any LangChain `provider:model` string, including Gemini or a local Ollama model |
| `LLM_REASONING_EFFORT` | low | gpt-oss only. Low keeps each call small and quick |
| `ADZUNA_MAX_CALLS_PER_RUN` | 6 | Searches per run, protects the free quota |
| `MIN_RELEVANT_POSTINGS` | 30 | Below this the agent broadens |
| `MAX_BROADEN_RETRIES` | 2 | How many times it may broaden |
| `LLM_MAX_CONCURRENCY` | 1 | Parallel batch calls, one at a time for free-tier rate limits |
| `BATCH_TOKEN_BUDGET` | 4000 | Posting text per analysis call, under Groq's 8000 tokens a minute |
| `DEMO_DELAY_SECONDS` | 0 | Demo mode only: a pause per model step, to preview the waiting screen |
| `CONFIDENCE_HIGH_N`, `CONFIDENCE_MEDIUM_N` | 30, 10 | Confidence thresholds |

## Currency

Salaries come in the country's own currency. Name another one in the request ("Data Analyst, Bangalore, salaries in USD") and the figures are converted with that day's European Central Bank rate from [Frankfurter](https://frankfurter.dev), free and keyless. The brief states the rate and its date. If the rate cannot be fetched, the brief stays in the local currency and says so. With `--user` (or `user_id` in the API) the choice is remembered for the next run.

## Run it with Docker

```bash
cp .env.example .env    # add the keys
docker compose up --build
```

Open http://localhost:3000. Paused runs and remembered preferences live in a Docker volume, so they survive a restart.

## Deploy (free tiers)

The API goes on Render and the web app on Vercel. Both have free plans that need no card.

1. **API on Render.** In the Render dashboard choose New, then Blueprint, and pick this repository. It reads `render.yaml`. Fill in `ADZUNA_APP_ID`, `ADZUNA_APP_KEY` and `GROQ_API_KEY` (`GOOGLE_API_KEY` is optional). Leave `API_CORS_ORIGINS` for step 3.
2. **Web app on Vercel.** Import the repository, set Root Directory to `frontend`, and add `NEXT_PUBLIC_API_URL` with the Render address (for example `https://joveo-scout-api.onrender.com`).
3. **Connect them.** Back in Render, set `API_CORS_ORIGINS` to the Vercel address and redeploy.

What the free plans mean for a demo:

- Render puts the API to sleep when nobody uses it, so the first request after a quiet spell can take about a minute. The page says so while it waits.
- Render's free disk is temporary, so paused runs and remembered currencies are lost when the service restarts or redeploys. For anything lasting, swap SQLite for Postgres (see Architecture).
- Every run counts against the Adzuna and Groq free quotas. `ADZUNA_MAX_CALLS_PER_RUN` caps the searches per run.

## Known limitations

- Groq's free tier allows about 8000 tokens a minute for gpt-oss-120b, so a full run can take a few minutes while the client waits out rate limits. The page shows each step and the time so far. Batches are sized to stay under that limit, and a batch that is still too large is split in half.
- Adzuna returns a short snippet of each posting, not the full text, so less common skills are undercounted. The brief says so.
- The hiring outlook reads demand only (how many employers are hiring, for how long, at what pay spread). There is no candidate supply data.
- Salary disclosure is low in some markets, India especially, so a band is often not possible. The brief reports the disclosure share instead of guessing.
- Adzuna covers 19 countries. Other locations get one question to pick a covered one, then a clear stop.
- The ad quality checks read the same short snippets with plain rules, so they are a floor. A scam phrase match is a reason to check an ad, not proof.
- `market_volume` is the largest total Adzuna reports for one search. Totals from overlapping searches cannot be added, so it is a floor, not a count.

## Docs

- [PRD](docs/PRD.md): users, scope, requirements.
- [Architecture](docs/Architecture.md): state, nodes, tools, thresholds, failure handling.
- [Rules](docs/Rules.md): engineering rules and the edge-case playbook.
- [Phases](docs/Phases.md): build plan and progress.
- [Design](docs/Design.md): the web interface.
- [Write-up](docs/WRITEUP.md) and [demo script](docs/DEMO_SCRIPT.md).
