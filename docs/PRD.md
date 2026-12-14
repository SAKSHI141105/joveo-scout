# PRD: Talent Market Scout Agent

Status: draft for approval.

## 1. Problem

Before a job ad campaign, Joveo clients ask their customer success manager three things: how competitive is this role in this location, what should we pay, and which skills should the job description lead with. CSMs answer by hand. It takes hours per role and the answer is rarely backed by evidence a client can check.

## 2. Users

| User | Need | How they use it |
|---|---|---|
| Joveo CSM (primary) | A defensible brief in minutes, not hours | Types a request, answers a question or two, hands the brief to the client. |
| Client hiring team (secondary) | Clear numbers they can trust | Reads the brief, clicks a number to see the postings behind it. |
| Assessment reviewer (now) | Proof of sound agent design | Runs it live on a role and location of their choosing. |

## 3. Goals and non-goals

**Goals**
- Turn a one-line hiring request into a structured market brief backed by real postings.
- Ask only when the request is genuinely ambiguous, and never more than 3 questions per round.
- Be honest about thin data: say so, tag confidence, never fill gaps with invented numbers.
- Run end to end on any role and supported location in under 2 minutes, at zero cost on free tiers.

**Non-goals (for this prototype)**
- Candidate supply data or candidate search.
- Salary prediction models. We report what postings disclose.
- Using Adzuna's own salary or market statistics endpoints (they are an off-the-shelf salary product).
- Multi-user accounts, billing, or client branding.
- Scraping any site.

## 4. User stories

1. As a CSM, I type "Data Analyst, Bangalore" and get a brief without being asked anything, because the request is clear.
2. As a CSM, I type "Engineer, Texas" and am asked which kind of engineer and which part of Texas, then the run continues with my answers.
3. As a CSM, if I answer vaguely ("any"), the agent asks once more, then proceeds and tells me what it assumed.
4. As a CSM, for a niche role in a small town, I still get a brief, clearly marked as thin data, instead of an error.
5. As a CSM, I can see how many postings each insight rests on and click through to them.
6. As a CSM, I can optionally review and edit the search plan before the agent fetches postings.
7. As a returning CSM, the agent remembers I prefer salaries in USD.
8. As a reviewer, I can clone the repo, add two free API keys, and run it in under 10 minutes.

## 5. Functional requirements

Each maps to an ID in `REQUIREMENTS_TRACE.md`.

| ID | Requirement | Trace |
|---|---|---|
| FR1 | Parse role, location and optional seniority, work mode, currency into typed state. | S1 |
| FR2 | Detect ambiguity; pause with 1 to 3 questions via `interrupt()`; resume with `Command(resume=...)` on the same thread. | S2, T2, T3 |
| FR3 | Skip the pause for clear requests. | S2b, T4 |
| FR4 | Draft a search plan: title variants, location, date range, target count. | S3a |
| FR5 | Fetch postings through a `@tool` bound to the model; the model chooses queries and pages. | S3b, T5, T7 |
| FR6 | Remove duplicates by provider id and by normalized title, company and location. | S3b |
| FR7 | If too few relevant postings, broaden and refetch, at most twice, then continue and say so. | S3c, T4 |
| FR8 | Analyse demand, compensation and skills; batch above 200 postings and merge. | S4a to S4e |
| FR9 | Produce the brief as Pydantic-validated JSON and as Markdown with all five sections. | S5a to S5h, T6 |
| FR10 | Confidence tag and postings count on every insight, by documented thresholds. | S5c, S5g |
| FR11 | Exactly one hiring outlook label with a one-line reason. | S5e, S5h |
| FR12 | Handle the five edge cases without crashing. | E1 to E5 |
| FR13 (extra) | Web UI that streams progress and handles both pauses. | R1 |
| FR14 (extra) | Optional plan approval pause. | R3 |
| FR15 (extra) | Retry with validation feedback, then a fallback model. | R5 |
| FR16 (bonus) | Remember user preferences such as currency across runs. | B1 |

## 6. Non-functional requirements

| Area | Target |
|---|---|
| Latency | Clear request end to end: p50 under 60 s, p95 under 120 s on free tiers. First progress event within 2 s. |
| Cost | Zero on free tiers. Per run: at most 15 Adzuna calls, roughly 6 to 15 LLM calls. |
| Reliability | No unhandled exception reaches the user. Every degradation appears in run notes. |
| Determinism | Same postings in, same numbers out (stats are pure functions; LLM temperature 0). |
| Traceability | Every number in the brief maps to posting ids. |
| Security | No secrets in the repo; posting text treated as untrusted; no PII stored beyond the user id. |
| Portability | Runs with `uv` locally or `docker compose up`; deployable on free Vercel and Render tiers. |

## 7. Success metrics

- Both sample runs complete from real API calls, with every number checkable against `postings` in the run log.
- 0 crashes across a 20-request smoke set (common roles, niche roles, tiny towns, vague requests, unsupported country).
- Unit test coverage of `analysis/` at least 90%; the graph covered by integration tests with recorded fixtures.
- A new person sets it up from the README in under 10 minutes.
- In the interview, a random role and location completes in under 2 minutes.

## 8. Assumptions

- Adzuna's free key covers the countries we need (India and the US for the samples). Rate limits on the free key are not documented on the public page; we design for tight limits with a per-run budget.
- Adzuna returns description snippets, not full text, so skill counts reflect what is visible in snippets.
- Salaries come in the country's currency; periods are mostly annual but not always.
- Groq (gpt-oss) and Gemini Flash free tiers are available without a card. Model names may change; they are set by env vars. (Groq gpt-oss became the default after Gemini returned 403 and Groq retired Llama.)
- One user at a time for the prototype.

## 9. Risks

| Risk | Impact | Mitigation |
|---|---|---|
| Free LLM tier limits during the live demo | Run stalls | Fallback model, `max_concurrency`, small prompts, a recorded run as backup. |
| Adzuna quota exhausted by testing | No data | Recorded fixtures for tests, per-run budget, cache during development. |
| Snippet-only descriptions | Skills undercounted | Say so in the brief and write-up; confidence reflects it. |
| Thin salary disclosure in India | No salary band | Report disclosure share honestly and skip the band under 5 disclosed salaries. |
| Model invents numbers | Loses the core criterion | Placeholders filled by code plus a validator. |
| Scope creep from extras | Unfinished core | Phases put every MUST first; extras are time-boxed. |

## 10. Open questions

1. Which free keys are available: Gemini, Groq, or both?
2. Should `REQUIREMENTS_TRACE.md` (which quotes the confidential PDF) stay out of the public repo?
3. When does the 3-day window end?
