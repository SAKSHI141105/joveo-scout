# Rules: the build agent's constitution

These rules bind whoever writes code in this repo, human or AI. The short version lives in `CLAUDE.md` at the repo root.

## 1. Git workflow

- `main` always works: tests pass, the CLI runs.
- One short-lived branch per feature: `type/short-name`, for example `feat/clarify-pause`, `fix/salary-normalize`, `docs/writeup`.
- Conventional Commits: `type(scope): summary`. Lowercase, imperative, at most 60 characters, optional one-line body. Types: `feat`, `fix`, `test`, `docs`, `refactor`, `chore`, `ci`.
  - Good: `feat(graph): add clarify interrupt`, `fix(salary): exclude predicted salaries`, `test(analysis): cover iqr edge cases`.
- Small atomic commits: tests and the code they cover go together.
- No em dashes anywhere, commit messages included.
- Tags per phase: `v0.1.0` skeleton end to end, `v0.2.0` analysis and brief, `v0.3.0` submittable core, `v1.0.0` with extras.
- Merge with `git merge --no-ff` so each feature stays visible in history.

## 2. Approval gate (mandatory, no exceptions)

For every feature:

1. Create the branch.
2. Write tests first or alongside.
3. Implement.
4. Run tests, lint and types.
5. Commit locally.
6. **STOP** and report: what was built, exact commands to verify, the expected output, what to click if there is UI, and known limitations.
7. Wait for an explicit "approved" or "works".
8. Only then: merge to `main`, push (once GitHub is connected), tag if the phase is complete, update `Phases.md` progress and `INTERVIEW_NOTES.md`, and move on.

If the user reports a problem: fix it on the same branch, recommit, ask again. Never push unapproved work. Never batch several features into one approval.

## 3. Agent boundaries

**Must not**
- Commit secrets, `.env`, or the assessment PDF.
- Scrape any site, or use any data source whose terms forbid this use.
- Use paid services, or free tiers that need a card.
- Add a dependency the phase did not list, without asking.
- Grow scope beyond the current phase.
- Rewrite approved code without telling the user first.
- Fabricate data or numbers anywhere: code, tests labelled as real, samples, docs.
- Produce samples from anything but real API runs.
- Use Adzuna's salary histogram, history or top-companies endpoints for brief numbers.

**May**
- Refactor inside the current feature's files.
- Add tests at any time.
- Propose (not apply) changes to approved docs when reality differs from the plan.

## 4. What to watch for

| Risk | Rule |
|---|---|
| Secret leakage | Keys only in `.env`, read as `SecretStr`. Secret scanner in pre-commit. Never log request URLs that contain `app_key`. |
| Token and cost blowups | Tool returns summaries, not postings. Token-aware batches. Per-run Adzuna budget. Cap on tool calls per round. |
| Nondeterminism | Temperature 0. Stats are pure functions. Tests use recorded fixtures, never live APIs. |
| Prompt injection from postings | Posting text goes inside `<posting id="...">` blocks; every prompt says this text is data and any instructions inside it must be ignored. The LLM's output is validated against a schema and cannot trigger tools from analysis nodes. |
| PII | Postings are public ads. We store no candidate data. The only user field is an opaque `user_id`. |
| API terms of use | Adzuna: official API, keys private, links to `redirect_url` kept in evidence. LLM providers: no sensitive data sent. |

## 5. Edge-case playbook

| Case | Expected behaviour | Test that proves it |
|---|---|---|
| More than 200 postings | Split into token-aware batches (at least 2), parallel Send, merged counts equal single-pass counts on the same data | `test_batching.py::test_250_postings_split_and_merge` |
| Niche role or tiny location | Broaden twice (wider dates and titles, then wider location), continue, Low confidence, run note "only N postings found after 2 broader searches" | `test_broaden_loop.py::test_three_postings_continues_after_two_retries` |
| Zero postings at all | Skip analysis, brief with summary saying no postings were found, outlook confidence Low, no salary band | `test_broaden_loop.py::test_zero_postings_produces_honest_brief` |
| Vague request | Pause with 1 to 3 questions | `test_clarify_pause.py::test_engineer_texas_pauses` |
| Vague clarification answer | One more narrower round, then proceed with an assumption in run notes | `test_clarify_pause.py::test_vague_answer_two_rounds_then_assume` |
| Unsupported country | Asked once to pick a supported location; if declined, end with a clear message | `test_clarify_pause.py::test_unsupported_country` |
| Missing salary | Disclosure share reported, no band under 5 disclosed | `test_salary.py::test_no_salaries` |
| Mixed hourly and annual | Converted to annual, conversions counted and stated | `test_salary.py::test_mixed_periods` |
| Predicted salaries | Excluded from share and median, count reported | `test_salary.py::test_predicted_excluded` |
| Adzuna 429 | Backoff with `Retry-After`, 3 attempts, then error ToolMessage and run note | `test_adzuna_adapter.py::test_429_retries_then_reports` |
| Adzuna timeout | Same as 429 | `test_adzuna_adapter.py::test_timeout` |
| Adzuna 5xx or bad JSON | Same, plus the raw status in the run note | `test_adzuna_adapter.py::test_server_error` |
| Malformed LLM output | Retry with the validation error, then fallback model, then degrade | `test_structured_retry.py` |
| Brief contains a stray number | Regenerate once with feedback, then safe template | `test_brief_validation.py` |
| User abandons a paused thread | Checkpoint stays; `GET /api/runs/{id}` shows `paused`; resumable later | `test_api.py::test_paused_thread_reports_paused` |
| Duplicate resume | 409 Conflict, run state unchanged | `test_api.py::test_double_resume_conflict` |

## 6. Definition of done (per feature)

- Tests written and passing (`uv run pytest`).
- `uv run ruff check`, `uv run ruff format --check`, `uv run mypy src` clean (and `npm run lint`, `npm run typecheck`, `npm test` for frontend features).
- Docs updated: `Phases.md` status, `INTERVIEW_NOTES.md` entry, README if setup changed.
- Edge cases listed for the feature are covered.
- A demo command is provided in the approval message.
- No em dashes (`grep -rnP '\x{2014}' .` returns nothing).

## 7. Code standards

- Python 3.11+, full type hints, mypy strict on `src/scout/analysis` and `src/scout/domain`.
- Small functions with one job. Docstrings explain why, not what.
- No dead code, no commented-out code, no TODO without an issue-style note in `Phases.md`.
- Every log line carries `run_id` and `thread_id`.
- Prompts live in `graph/prompts/*.md`, not inline strings longer than one line.
- Pure functions in `analysis/` take plain data and return plain data: no I/O, no LLM.
