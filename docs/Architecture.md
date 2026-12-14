# Architecture

Status: draft for approval. Nothing here is built yet. Library calls marked "verify" get checked against the installed version in the feature that uses them (LangGraph 1.3, LangChain 1.6 at the time of writing).

## 1. Principles

1. **The graph is the design.** Every routing decision is a named conditional edge in `graph/routing.py`. Nodes do one job and never decide where to go next.
2. **Code computes numbers, the LLM writes words.** Counts, medians, quartiles, shares, recency, employer and skill tallies all come from plain Python over posting ids. The LLM classifies relevance, extracts skills, merges spelling variants and writes prose. The LLM never types a digit into the brief (section 8).
3. **Ports and adapters.** The agent depends on interfaces (`JobsProvider`, `ChatModels`, `FxRates`, LangGraph `BaseCheckpointSaver` and `BaseStore`), never on a vendor SDK directly. Adzuna, Gemini and Groq are swappable adapters.
4. **Every external call can fail politely.** Timeouts, bounded retries, a fallback, and a line in `run_notes` saying what happened. A run never crashes into a stack trace for the user.
5. **Posting text is untrusted data.** It is wrapped in clearly delimited blocks and the prompts say it may contain instructions that must be ignored.

## 2. System diagram

```mermaid
flowchart LR
  subgraph Client
    UI[Next.js UI<br/>SSE consumer]
    CLI[CLI<br/>python -m scout]
  end
  subgraph Backend[FastAPI backend]
    API[api/routes.py<br/>runs, resume, stream, brief]
    G[LangGraph app<br/>graph/builder.py]
    AN[analysis/<br/>deterministic stats]
  end
  subgraph Adapters
    JP[adapters/adzuna.py<br/>JobsProvider]
    LLM[adapters/llm_factory.py<br/>primary + fallback]
    FX[adapters/fx_frankfurter.py<br/>optional]
  end
  subgraph Persistence
    CP[(Checkpointer<br/>MemorySaver or SqliteSaver)]
    ST[(Store<br/>user preferences)]
  end
  UI -- POST + SSE --> API
  CLI --> G
  API --> G
  G --> AN
  G --> JP --> ADZ[(Adzuna Search API)]
  G --> LLM --> PROV[(Gemini / Groq / Ollama)]
  G --> FX
  G <--> CP
  G <--> ST
```

## 3. Graph

```mermaid
flowchart TD
  START([START]) --> intake_parse
  intake_parse --> clarity_check
  clarity_check -->|unclear and rounds left| ask_user
  clarity_check -->|clear, or rounds used up| plan_search
  ask_user -. "interrupt() ... Command(resume=answers)" .-> clarity_check
  plan_search -->|REQUIRE_PLAN_APPROVAL| approve_plan
  plan_search -->|no approval needed| fetch_agent
  approve_plan -. "interrupt() ... Command(resume=decision)" .-> fetch_agent
  fetch_agent -->|model asked for a tool and budget left| tools
  tools --> fetch_agent
  fetch_agent -->|model is done or budget used| dedupe_and_filter
  dedupe_and_filter --> sufficiency_check
  sufficiency_check -->|too few and retry_count < 2| broaden_search
  broaden_search --> fetch_agent
  sufficiency_check ==>|"enough, or retries used: Send() per batch"| analyse_batch
  sufficiency_check -->|zero postings| merge_analysis
  analyse_batch --> merge_analysis
  merge_analysis --> compute_stats
  compute_stats --> write_brief
  write_brief --> validate_brief
  validate_brief -->|failed and attempt left| write_brief
  validate_brief -->|valid, or use safe template| finalize
  finalize --> END([END])
```

The two decisions the PDF requires are `route_after_clarity` (clarify or skip) and `route_after_sufficiency` (enough postings or broaden). `route_after_sufficiency` also performs the Send fan-out, so "enough" leads straight into parallel batches. The other edges (`route_after_plan`, `route_after_fetch`, `route_after_validate`) are small guards that keep loops bounded.

The diagram is also exported from code (`graph.get_graph().draw_mermaid()`) into `docs/graph.mmd` by a test, so it cannot drift from the real graph.

## 4. State schema

`ScoutState` is a `TypedDict`. Values inside it are Pydantic models from `domain/`. A field gets a reducer only when several writes must combine (parallel batches, accumulating postings, history lists). Everything else is overwritten by the last writer.

| Field | Type | Written by | Reducer | Why it exists |
|---|---|---|---|---|
| `raw_request` | `str` | input | overwrite | The user's words, kept verbatim for run notes. |
| `user_id` | `str` | input | overwrite | Key for long-term preferences in the Store. Defaults to `"anonymous"`. |
| `parsed_request` | `ParsedRequest` | `intake_parse`, `clarity_check` | overwrite | Role, location, country code, seniority, work mode, currency. Refined after each answer. |
| `request_clear` | `bool` | `clarity_check` | overwrite | Read by `route_after_clarity`. |
| `ambiguities` | `list[str]` | `clarity_check` | overwrite | What is unclear, in plain words. Feeds question generation and run notes. |
| `clarification_questions` | `list[ClarifyingQuestion]` | `clarity_check` | overwrite | The 1 to 3 questions for the current round, each with id, text and suggested options. |
| `clarification_answers` | `list[QAPair]` | `ask_user` | `operator.add` | Every question and answer across rounds. Goes into run notes. |
| `clarify_rounds` | `int` | `ask_user` | overwrite | Bounds the clarify loop at `MAX_CLARIFY_ROUNDS` (2). |
| `search_plan` | `SearchPlan` | `plan_search`, `approve_plan`, `broaden_search` | overwrite | Title variants, location, radius, country, date range, target postings count. |
| `plan_approved` | `bool` | `approve_plan` | overwrite | True when approved by the user or approval is off. |
| `messages` | `list[AnyMessage]` | `fetch_agent`, `tools` | `add_messages` | The tool-calling conversation. `ToolNode` reads and writes this key. |
| `postings` | `list[Posting]` | `search_jobs` tool via `Command` | `operator.add` | Raw postings from every call, every attempt. Never edited, so evidence is preserved. |
| `fetch_calls` | `int` | `search_jobs` tool | `operator.add` | Adzuna calls used this run. Enforces `ADZUNA_MAX_CALLS_PER_RUN`. |
| `fetch_errors` | `list[str]` | `search_jobs` tool | `operator.add` | Rate limits, timeouts, HTTP errors, in plain words. |
| `market_volume` | `int or None` | `search_jobs` tool | overwrite | Adzuna's reported total for the primary query (a demand signal). |
| `deduped_postings` | `list[Posting]` | `dedupe_and_filter` | overwrite | Unique postings. |
| `prefilter_relevant_ids` | `list[str]` | `dedupe_and_filter` | overwrite | Cheap title-match relevance, used only for the sufficiency decision. |
| `retry_count` | `int` | `broaden_search` | overwrite | Broaden attempts so far, max 2. |
| `broaden_history` | `list[str]` | `broaden_search` | `operator.add` | What changed on each broaden, for run notes. |
| `batch_results` | `list[BatchResult]` | `analyse_batch` (parallel) | `operator.add` | Per-batch LLM extraction. The reducer merges parallel writes safely. |
| `merged_analysis` | `MergedAnalysis` | `merge_analysis` | overwrite | Relevant ids confirmed by the LLM, canonical skills per posting, work mode, seniority. |
| `stats` | `MarketStats` | `compute_stats` | overwrite | Every number in the brief, each with the posting ids behind it. |
| `brief_draft` | `BriefNarrative or None` | `write_brief` | overwrite | The model's wording, waiting for `validate_brief`. None means use the safe template. |
| `brief_attempts` | `int` | `write_brief` | overwrite | Bounds the regenerate loop (max 2 attempts). |
| `brief_feedback` | `str or None` | `validate_brief` | overwrite | Why the last draft failed, fed into the next attempt. |
| `brief` | `MarketBrief` | `validate_brief`, `finalize` | overwrite | The structured output. `finalize` adds the run notes. |
| `brief_markdown` | `str` | `finalize` | overwrite | Rendered from `brief` by code, not by the LLM. |
| `run_notes` | `list[str]` | any node | `operator.add` | Degradations, fallbacks, broaden notes, data caveats. |
| `assumptions` | `list[str]` | any node | `operator.add` | Every assumption made (currency, period conversion, interpretation of a vague answer). |

Domain models (in `domain/models.py` and `domain/brief.py`):

```python
class ParsedRequest(BaseModel):
    role: str
    location: str
    country_code: str | None  # Adzuna country, e.g. "in", "us"
    seniority: Literal["intern", "junior", "mid", "senior", "lead", "any"] | None
    work_mode: Literal["onsite", "remote", "hybrid", "any"] | None
    currency: str | None  # ISO 4217, from user or Store


class SearchPlan(BaseModel):
    title_variants: list[str]  # 1 to 5, e.g. ["data analyst","business analyst"]
    location: str  # Adzuna "where"
    country_code: str
    distance_km: int | None
    max_days_old: int  # default 60, so ads still open after 30 days are visible
    target_postings: int  # default 150


class Posting(BaseModel):
    id: str  # "adzuna:4512345678"
    title: str
    company: str | None
    location: str
    created_at: datetime
    url: str
    snippet: str
    salary_min: float | None
    salary_max: float | None
    salary_is_predicted: bool
    currency: str
    contract_time: str | None
    contract_type: str | None
```

## 5. Node contracts

| Node | Reads | Writes | LLM? | On failure |
|---|---|---|---|---|
| `intake_parse` | `raw_request`, Store prefs | `parsed_request`, `assumptions` | yes, structured `ParsedRequest` | Fallback model, then a regex split on the comma ("role, location") with an assumption note. |
| `clarity_check` | `parsed_request`, `clarification_answers`, `clarify_rounds` | `request_clear`, `ambiguities`, `clarification_questions`, refined `parsed_request` | yes, structured `ClarityVerdict` | Treat as unclear only if role or location is empty, else clear with an assumption. |
| `ask_user` | `clarification_questions` | `clarification_answers`, `clarify_rounds` | no | Nothing before `interrupt()`, so re-execution on resume is safe. |
| `plan_search` | `parsed_request` | `search_plan` | yes, structured `SearchPlan` | Default plan: role as the only variant, location as given, 60 days, 150 target. |
| `approve_plan` | `search_plan` | `search_plan`, `plan_approved` | no | Invalid edit is rejected with a message and asked again (bounded). |
| `fetch_agent` | `search_plan`, `messages`, `fetch_calls` | `messages` (AI message, maybe with tool calls) | yes, `bind_tools([search_jobs])` | Model error: stop fetching, note it, continue with postings so far. |
| `tools` (ToolNode) | tool calls | `postings`, `fetch_calls`, `fetch_errors`, `market_volume`, `messages` | no | Tool never raises. It returns an error ToolMessage so the model can adapt. |
| `dedupe_and_filter` | `postings`, `search_plan` | `deduped_postings`, `prefilter_relevant_ids` | no | Pure code. |
| `sufficiency_check` | `prefilter_relevant_ids`, `retry_count` | `run_notes` when continuing short | no | Pure code. |
| `broaden_search` | `search_plan`, `retry_count` | `search_plan`, `retry_count`, `broaden_history`, `messages` | yes, suggests broader titles | Deterministic broadening (step 1: 60 days and +2 title variants; step 2: country-wide location). |
| `analyse_batch` | its Send payload: batch id, postings, role | `batch_results` | yes, structured `BatchExtraction` | Split the batch in half once on size errors; then mark the batch failed and continue. |
| `merge_analysis` | `batch_results`, `deduped_postings` | `merged_analysis` | yes, one call to merge skill variants | Alias map only, with a note. |
| `compute_stats` | `merged_analysis`, `deduped_postings`, `market_volume`, `parsed_request` | `stats`, `assumptions` | no | Pure code. |
| `write_brief` | `stats`, `parsed_request`, `brief_feedback` | `brief`, `brief_attempts` | yes, structured `BriefNarrative` | Retry and fallback inside `structured_call`, then the safe template. |
| `validate_brief` | `brief`, `stats` | `brief_feedback` | no | Pure code checks (section 8). |
| `finalize` | everything | `brief`, `brief_markdown`, Store prefs | no | Pure code. |

## 6. Tool contract

```python
@tool
async def search_jobs(
    what: str,  # keywords, e.g. "data analyst"
    where: str,  # e.g. "Bangalore"; empty means the plan's
    state_in: Annotated[Any, InjectedState],  # injected, hidden from the model
    call_id: Annotated[str, InjectedToolCallId],  # injected
    page: int = 1,  # 1-based
    max_days_old: int | None = None,  # default: the plan's (60)
) -> Command:
    """Search live job postings. Returns how many came back, how many are new,
    how many exist in total, a few sample titles and the searches left."""
    ctx = get_runtime(ScoutContext).context  # jobs provider and settings
```

The country is not a tool argument: it always comes from the search plan, so the model cannot search a market the user did not ask about. State and the runtime context are injected instead of using a typed `ToolRuntime`, because pydantic would otherwise try to build a schema for the context's Protocol fields.


- The model sees only a compact summary per call: `{"returned": 50, "new_unique": 41, "total_available": 1834, "sample_titles": [...], "searches_left": 9}`. Full postings go straight into state through `Command(update={"postings": [...], ...})`, so 50 job ads never flood the context window.
- `results_per_page` is fixed at 50 by the adapter (Adzuna's practical max).
- Guards: max 8 tool calls per fetch round, `ADZUNA_MAX_CALLS_PER_RUN` overall, and `route_after_fetch` stops the loop when either is hit.
- The adapter: `httpx.AsyncClient(timeout=10s)`, `tenacity` retry on 429, 5xx and timeouts with exponential backoff and jitter (3 attempts, honours `Retry-After`), then a typed `JobsProviderError`. The tool turns that into a ToolMessage like "Adzuna rate limit hit, retried 3 times. Try fewer calls." and a `fetch_errors` entry.
- Supported Adzuna countries are listed in the adapter. A location in an unsupported country is caught in `clarity_check` and the user is told plainly.

## 7. Deterministic analysis

**Dedupe** (`analysis/dedupe.py`): key = provider id; second key = `normalize(title) | normalize(company) | normalize(location)`, where normalize lowercases, strips punctuation, seniority words and extra spaces. First seen wins; duplicates are counted in run notes.

**Prefilter relevance** (sufficiency only): a posting passes if its normalized title shares a meaningful token with any title variant. Final relevance comes from the LLM in `analyse_batch`.

**Salary** (`analysis/salary.py`):
1. Only postings with `salary_is_predicted == False` and at least one of min or max count as disclosing pay. Adzuna's predicted salaries are excluded from both the disclosure share and the median, and the count excluded is reported.
2. Point value per posting = midpoint of min and max (or the single value).
3. Period detection, in order: a period the LLM read explicitly in the text (`salary_period`); then a strict text check where a period word counts only beside a number ("45/hr", "35k p.a.", "12 LPA") or in a pay phrase ("hourly rate", "per annum"), and two different periods in one snippet count as none; then magnitude by currency (for example USD under 200 is hourly, INR under 1,00,000 is monthly). Conversion to annual: hourly x 2080, daily x 260, weekly x 52, monthly x 12. Conversions and magnitude guesses are counted and stated. INR values under 100 next to "LPA" or "lakh" are read as lakhs.
   Zero or negative values count as missing, and a min above the max is swapped. Values more than `SALARY_OUTLIER_FACTOR` (5) times away from the median are dropped and counted.
4. Currency: Adzuna returns the country's currency. If the user asked for another currency, convert with a daily ECB rate from Frankfurter (free, no key), state the rate and date; if that fails, keep the native currency and say so.
5. Median and middle 50% via `statistics.quantiles(n=4, method="inclusive")`. Under `MIN_DISCLOSED_SALARIES` (5) disclosed salaries: no band and no median, only the lowest and highest figure, Low confidence, and the brief says why.

**Skills** (`analysis/skills.py`): the LLM extracts skills per posting as written. Code normalizes (lowercase, strip, collapse spaces), applies a static alias map (`postgres`, `postgresql`, `psql` to `PostgreSQL`; `ms excel`, `excel` to `Excel`; `power bi`, `powerbi` to `Power BI`, and so on), then one LLM call clusters the remaining unknown variants, constrained so it can only map among strings it was given. Each posting contributes a skill at most once (a `set` per posting).

**Demand** (`analysis/stats.py`): relevant count, distinct employers (grouped case-insensitively; no company means no employer), top 5 employers with counts, shares and posting ids, `market_volume` as the largest total Adzuna reported for one search (totals from overlapping searches cannot be added), recency (median age in days, share posted in the last 7 and 30 days, fresh and stale posting ids). Recency shares are over dated postings only.

**Confidence** (`analysis/confidence.py`), applied to every insight from its own sample size `n` and a consistency check:

| Tag | Rule | Why |
|---|---|---|
| High | `n >= 30` and consistent | Around 30 observations, a median or a share stops moving much when one posting is added or removed, and a CSM can repeat it to a client. |
| Medium | `10 <= n < 30`, or `n >= 30` but inconsistent | Enough to show a direction, not enough to quote as a fact. |
| Low | `n < 10` | One posting can swing the result. Directional only. |

Consistency per insight type: salary is consistent when `(P75 - P25) / median <= 0.6`; a skill share is consistent when the skill appears in at least 25% of postings; demand is consistent when postings come from at least 5 distinct employers (one employer mass-posting is not a market); recency is always consistent (it is a plain count). Thresholds live in config so they can be tuned after looking at real runs.

**Hiring outlook** (`analysis/outlook.py`). Adzuna shows demand only, not candidate supply, so the outlook is a demand-side estimate and the write-up says so. Signals and first-match rules:

| Signal | Definition |
|---|---|
| `fresh_volume` | relevant postings from the last 30 days |
| `employer_breadth` | distinct employers among relevant postings |
| `top3_share` | share of relevant postings from the top 3 employers |
| `stale_share` | share of relevant postings older than 30 days (ads that stay open). Searches default to the last 60 days so this is visible; broadening widens to 120. |
| `pay_dispersion` | `(P75 - P25) / median`, only with 5+ disclosed salaries |

1. **Hard to fill** if `fresh_volume >= 20` and (`stale_share >= 0.4` or `pay_dispersion >= 0.6`): strong demand plus ads that stay open or stretched pay.
2. **Competitive** if `employer_breadth >= 15` and `top3_share < 0.5`, or `fresh_volume >= 50` from at least 5 employers: many employers chasing the same profile. One employer flooding the board does not count.
3. **Favourable** otherwise.

The label is picked by code. The LLM writes only the one-line reason, from the signals it is handed. The outlook also carries its own confidence from the relevant count.

## 8. Structured output and grounding

`adapters/llm_factory.py::structured_call(schema, messages)`:

1. `primary.with_structured_output(schema, include_raw=True)`.
2. If parsing fails, append a message with the Pydantic validation error ("field `label` must be one of ...") and try once more.
3. If it still fails, or the provider errors (429, 5xx, timeout), repeat steps 1 and 2 with the fallback model.
4. If everything fails, raise `StructuredOutputError`. The calling node degrades and writes a run note naming the model and the error.

**Which insights exist is decided by code** (`analysis/insights.py`): demand volume, recency (when postings carry dates), pay band or disclosure, top skills and seniority mix (when postings state a level). Each comes with its confidence, the count behind it, its evidence ids, the placeholders it may use and a plain safe wording.

**The LLM never types a number.** `BriefNarrative` text fields use placeholders from an allowed list, for example `"Bangalore has {relevant_count} open Data Analyst roles, with a median of {salary_median}."`. Code fills placeholders from `stats` with proper formatting (INR in lakhs, USD with commas). `validate_brief` rejects any narrative that contains a digit outside a placeholder or an unknown placeholder, feeds the reason back once, and on a second failure uses a plain safe template. This is how "every number traces back to real postings" is enforced, not just hoped for.

The final `MarketBrief` is assembled by code from `stats` plus the narrative:

```python
class Insight(BaseModel):
    id: str
    dimension: Literal["demand", "compensation", "skills"]
    finding: str  # filled narrative
    confidence: Literal["High", "Medium", "Low"]
    postings_count: int  # n behind this finding
    evidence_ids: list[str]  # posting ids, for the evidence drawer


class Recommendations(BaseModel):
    job_title: str  # chosen by LLM from observed titles only
    salary_band: SalaryBand | None  # P25 to P75, None when under 5 disclosed
    top_skills: list[str]  # top 5 by count, from code


class HiringOutlook(BaseModel):
    label: Literal["Favourable", "Competitive", "Hard to fill"]
    reason: str  # one line, max 160 chars
    confidence: Literal["High", "Medium", "Low"]


class RunNotes(BaseModel):
    questions_and_answers: list[QAPair]
    postings_fetched: int
    postings_unique: int
    postings_relevant: int
    postings_analysed: int
    broaden_attempts: list[str]
    assumptions: list[str]
    issues: list[str]  # API errors, fallbacks, data caveats


class MarketBrief(BaseModel):
    role: str
    location: str
    generated_at: datetime
    summary: str  # 2 to 3 sentences, validated
    insights: list[Insight]
    recommendations: Recommendations
    hiring_outlook: HiringOutlook
    run_notes: RunNotes
```

## 9. Interrupt and resume, step by step

Example: `"Engineer, Texas"` on `thread_id = "t-42"`, with the SQLite checkpointer.

**Step 1. Start.** `await graph.ainvoke({"raw_request": "Engineer, Texas", "user_id": "u1"}, {"configurable": {"thread_id": "t-42"}})`.

**Step 2. `intake_parse` runs.** State after (checkpoint 1 saved):
```json
{"raw_request": "Engineer, Texas",
 "parsed_request": {"role": "Engineer", "location": "Texas", "country_code": "us",
                    "seniority": null, "work_mode": null, "currency": "USD"}}
```

**Step 3. `clarity_check` runs.** State after (checkpoint 2):
```json
{"request_clear": false, "clarify_rounds": 0,
 "ambiguities": ["Engineer could be software, civil, mechanical or electrical",
                 "Texas could mean the whole state or one city"],
 "clarification_questions": [
   {"id": "q1", "text": "Which kind of engineer are you hiring?",
    "options": ["Software", "Civil", "Mechanical", "Electrical"]},
   {"id": "q2", "text": "All of Texas, or one city?",
    "options": ["Whole state", "Austin", "Dallas", "Houston"]}]}
```
`route_after_clarity` sees `request_clear == false` and `clarify_rounds (0) < 2`, so it returns `"ask_user"`.

**Step 4. `ask_user` pauses.**
```python
def ask_user(state):
    answers = interrupt(
        {"type": "clarify", "questions": state["clarification_questions"]}
    )
    return {
        "clarification_answers": pair(state["clarification_questions"], answers),
        "clarify_rounds": state["clarify_rounds"] + 1,
    }
```
`interrupt()` raises internally. LangGraph saves checkpoint 3 with `ask_user` marked as the pending task and the payload stored as an `Interrupt`. The stream yields `{"__interrupt__": [Interrupt(value={...questions...}, id="...")]}` and the call returns. The process can now stop completely; the paused run lives in SQLite.

**Step 5. The user answers.** The UI or CLI shows the questions. The user picks "Software" and "Austin".

**Step 6. Resume.** `await graph.ainvoke(Command(resume={"q1": "Software", "q2": "Austin"}), {"configurable": {"thread_id": "t-42"}})`. LangGraph loads the latest checkpoint for `t-42`, sees `ask_user` pending, and **runs `ask_user` again from its first line**. This time `interrupt()` does not raise; it returns `{"q1": "Software", "q2": "Austin"}`. That is why nothing with side effects may sit before `interrupt()`: it runs twice. State after (checkpoint 4):
```json
{"clarify_rounds": 1,
 "clarification_answers": [
   {"question": "Which kind of engineer are you hiring?", "answer": "Software"},
   {"question": "All of Texas, or one city?", "answer": "Austin"}]}
```

**Step 7. Back to `clarity_check`** (fixed edge `ask_user -> clarity_check`). With the answers it refines `parsed_request` to `{"role": "Software Engineer", "location": "Austin, TX"}` and sets `request_clear: true`. The edge routes to `plan_search` and the run carries on.

**Vague answer.** If the user had answered "any", `clarity_check` would still be unclear, `clarify_rounds` is 1, so it asks one narrower question. After round 2, `route_after_clarity` proceeds anyway and `clarity_check` records an assumption such as "Interpreted 'Engineer' as Software Engineer, the largest engineering category in the first search" in `assumptions`.

**Duplicate resume.** Before resuming, the API calls `graph.aget_state(config)`. If `snapshot.interrupts` is empty, it returns `409 Conflict: nothing to resume`. If the client sends an interrupt id that does not match the pending one, it also returns 409. This makes double clicks harmless.

**Abandoned thread.** A paused thread simply stays in the checkpointer. It can be resumed later with the same `thread_id`. Cleanup of old threads is a scale-up item.

## 10. Send fan-out, step by step

Example (with the older budget of 12000; the default is now 4000 for Groq's free limit, so about 26 postings per batch): 450 unique postings, `BATCH_TOKEN_BUDGET = 12000`, estimated 150 tokens per posting.

1. `route_after_sufficiency` decides there is enough data. It computes `batch_size = min(200, 12000 // 150) = 80`, so 6 batches (80 x 5 + 50).
2. It returns `[Send("analyse_batch", {"batch_id": i, "postings": chunk, "role": "Data Analyst"}) for i, chunk in enumerate(chunks)]`.
3. LangGraph runs the 6 `analyse_batch` tasks in the same superstep, in parallel (bounded by `max_concurrency` in the run config so free-tier rate limits are respected). Each task gets **only its payload**, not the whole state.
4. Each returns `{"batch_results": [BatchResult(batch_id=i, items=[...])]}`. Because `batch_results` uses `operator.add`, the six lists are concatenated instead of overwriting each other.
5. When the superstep finishes, `merge_analysis` runs once with all six results in state.

With 120 postings the same code yields a single batch, so there is one path to test. With more than 200 postings there are always at least two batches, which satisfies the PDF rule literally.

## 11. API

| Method and path | Body | Returns |
|---|---|---|
| `POST /api/runs` | `{"request": "Engineer, Texas", "user_id": "u1", "require_plan_approval": false}` | SSE stream. First event `run_started {thread_id}`. |
| `POST /api/runs/{thread_id}/resume` | `{"interrupt_id": "...", "resume": {...}}` | SSE stream continuing the run. 409 if nothing is pending. |
| `GET /api/runs/{thread_id}` | | `{"status": "running" or "paused" or "done" or "failed", "interrupt": {...} or null, "brief": {...} or null}` |
| `GET /api/runs/{thread_id}/brief?format=json or md` | | The brief. |
| `GET /api/runs/{thread_id}/postings?ids=a,b` | | Postings behind an insight, for the evidence drawer. |
| `GET /api/users/{user_id}/preferences`, `PUT` same | `{"currency": "INR"}` | Stored preferences. |
| `GET /api/health` | | `{"ok": true}` |

SSE event types: `run_started`, `node_started`, `node_finished` (node name plus a short human summary), `tool_call` (arguments the model chose), `interrupt` (questions or plan), `brief` (final JSON), `error`, `heartbeat` (every 15 seconds so proxies keep the connection open). Built from `graph.astream(..., stream_mode=["updates", "custom"])` plus `get_stream_writer()` for progress messages. The client uses `fetch` with a streamed body (EventSource only supports GET).

```mermaid
sequenceDiagram
  participant U as UI
  participant A as FastAPI
  participant G as Graph
  participant C as Checkpointer
  U->>A: POST /api/runs {request}
  A->>G: astream(input, thread_id)
  G->>C: save after each node
  G-->>A: __interrupt__ (questions)
  A-->>U: SSE interrupt
  U->>A: POST /resume {answers}
  A->>C: aget_state: is ask_user pending?
  A->>G: astream(Command(resume=answers))
  G-->>A: node updates ... brief
  A-->>U: SSE brief
```

## 12. Folder structure

```
joveo-scout/
  backend/
    pyproject.toml              # uv managed, ruff, mypy, pytest config
    src/scout/
      config.py                 # pydantic-settings, SecretStr for keys
      logging.py                # JSON logs with run_id, thread_id
      domain/                   # pure Pydantic models, no vendor imports
        models.py  brief.py
      ports/                    # Protocols the core depends on
        jobs.py  llm.py  fx.py
      adapters/                 # vendor code lives only here
        adzuna.py  llm_factory.py  fx_frankfurter.py
      analysis/                 # deterministic, no LLM, fully unit tested
        dedupe.py  salary.py  skills.py  stats.py  confidence.py  outlook.py  batching.py
      graph/
        state.py  builder.py  routing.py  tools.py  deps.py
        nodes/  intake.py clarify.py plan.py fetch.py dedupe.py
                sufficiency.py broaden.py analyse.py merge.py stats.py brief.py finalize.py
        prompts/  *.md          # one file per prompt, versioned in the file header
      render/markdown.py
      api/  app.py  routes.py  sse.py
      cli.py                    # python -m scout run "Data Analyst, Bangalore"
    tests/
      unit/  integration/  fixtures/adzuna/*.json  fixtures/llm/*.json
  frontend/                     # Next.js App Router, Tailwind, shadcn/ui
  samples/
    clear-data-analyst-bangalore/   brief.json brief.md questions.json run.log
    ambiguous-engineer-texas/       brief.json brief.md questions.json run.log
  docs/                         # these documents, WRITEUP.md, DEMO_SCRIPT.md
  docker-compose.yml  .github/workflows/ci.yml  .env.example  README.md
```

## 13. Config and secrets

- `config.py` loads `.env` through `pydantic-settings`. Keys are `SecretStr`, so they never print in logs or tracebacks.
- Dependencies (jobs provider, models, FX) are built once at startup in `graph/deps.py` and passed to nodes and the tool through LangGraph's runtime context (`context_schema`, verify), not through global variables. Tests pass fakes the same way.
- A pre-commit secret scanner blocks commits containing keys. `.gitignore` blocks `.env` and PDFs.

## 14. Logging

Standard library `logging` with a small JSON formatter. `run_id` and `thread_id` are stored in `contextvars` and added to every line. Each node logs start, end, duration and a summary. LLM calls log model name, latency, token usage when the provider reports it, and whether the fallback was used. Posting text and keys are never logged.

## 15. Scale-up seams (documented, not built)

| Item | Where it plugs in |
|---|---|
| More job sources (Jooble, USAJobs, company ATS feeds) | New class implementing `ports/jobs.py::JobsProvider`; `search_jobs` takes a `source` argument. |
| Redis cache and shared rate-limit budget | Decorator around `JobsProvider.search`, keyed by query hash. |
| Task queue for long runs (Arq or Celery) | `api/routes.py` enqueues; worker runs the same compiled graph; SSE reads from Redis pub/sub. |
| Postgres checkpointer and store | `graph/builder.py::build_checkpointer`, swap to `PostgresSaver` and `PostgresStore`. No node changes. |
| Auth and multi-tenant threads | FastAPI dependency sets `user_id` and a tenant prefix on `thread_id`. |
| Per-client brand templates for the brief | `render/` gets a template registry keyed by client. |
| Scheduled market refreshes | Cron triggers `POST /api/runs` with a saved request; briefs stored by role and location. |
| Evaluation harness with golden sets | `tests/eval/`: recorded postings plus expected stats and rubric checks on the narrative. |
| Cost and latency dashboards, self-hosted Langfuse or OpenTelemetry | Callback handler attached in `adapters/llm_factory.py`; spans per node from the logging layer. |
| Prompt versioning | `graph/prompts/*.md` already carry a version header; log it per call. |
| Vector store of historical briefs | New port `BriefArchive`; `plan_search` can look up similar past briefs. |

## 16. Key tradeoffs

| Decision | Chosen | Alternative | Why |
|---|---|---|---|
| State type | `TypedDict` with Pydantic values | Pydantic state model | Reducers via `Annotated` are simplest with TypedDict; domain values still get validation. |
| Tool loop | Graph-level `fetch_agent` and `ToolNode` | Calling Adzuna directly from a node | The PDF asks for the model to decide how to use the tool; the loop also shows in the graph diagram. |
| Who computes numbers | Python | LLM | Traceability and repeatability. LLM arithmetic over 300 postings is unreliable. |
| Numbers in prose | Placeholders filled by code | Free text checked afterwards | Makes invented figures impossible, not just unlikely. |
| Relevance for sufficiency | Cheap title match | LLM classification before the loop | Keeps the broaden loop fast and free; the LLM still confirms relevance during analysis. |
| Streaming | SSE | WebSockets | One-way server to client is all we need; plain HTTP, simpler to deploy. |
| Checkpointer | SQLite locally | Postgres | Zero setup, survives restarts; Postgres is a one-line swap later. |
| Main model | Groq gpt-oss-120b free tier (fallback gpt-oss-20b) | Gemini Flash free tier | Gemini was the first choice, but its free tier returned 403 for this project and Groq retired Llama. gpt-oss runs on one free key and uses JSON schema mode for reliable structured output. |
| Plan approval | Off by default, on in the UI | Always on | The PDF wants the clear sample to "go straight through". |
