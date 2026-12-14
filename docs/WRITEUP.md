# Talent Market Scout: write-up

## Architecture

The agent is a LangGraph `StateGraph` with a typed state, a SQLite checkpointer and a runtime context that carries the settings, the jobs provider and the models. Nodes are small async functions; routing functions are pure and read only state, so every branch is unit-testable.

The flow is: parse the request, judge clarity, plan a search, let the model search with a tool, remove duplicates, decide whether there is enough data, analyse in parallel, compute the figures, write and check the brief. It runs from a CLI, or from a FastAPI server that streams each finished step as server-sent events to a Next.js page.

Three choices carry most of the weight:

- **The model decides language, code decides numbers.** The model parses requests, suggests title variants, picks search calls, labels postings (relevant or not, skills, seniority) and writes sentences. Python computes every count, share, median, confidence tag and the outlook label. The brief's wording uses placeholders such as `{salary_median}`, and a validator rejects any typed digit, so a number in the brief can only come from the postings.
- **The tool keeps the context small.** `search_jobs` returns a one-line summary to the model (returned, new, total available, sample titles, searches left) and writes full postings straight into state with `Command`. Fifty job ads never enter the prompt.
- **Parallel batches with `Send`.** Postings are split into batches sized to a token budget (26 postings by default, so each call stays under Groq's free limit of 8000 tokens a minute) and analysed in the same step. Results combine through a list reducer and are merged in queue order, so four batches give exactly the same result as one.

Models are configured as `provider:model` strings through `init_chat_model`: Groq gpt-oss-120b as primary and gpt-oss-20b as fallback, on Groq's free tier. Gemini was the first choice, but its free tier returned 403 for my project, and Groq retired its Llama models, so both now run on one free Groq key. gpt-oss uses Groq's JSON schema mode instead of tool calls, because tool calls often came back as malformed JSON. Structured output is retried once with the validation error, then the fallback is tried, then the node degrades with a note.

## Human in the loop

The agent asks only when guessing would change the result. `clarity_check` lets the model name ambiguities and draft up to 3 questions with options; code caps rounds at 2 and turns any remaining doubt into a stated assumption. `ask_user` calls `interrupt()`, the checkpoint is saved, and the run can be resumed later with `Command(resume=...)`, from the CLI or after a restart.

A clear request such as "Data Analyst, Bangalore" asks nothing. "Engineer, Texas" asks which kind of engineer and which part of Texas. A location outside Adzuna's 19 countries gets one question to pick a covered place, then a clear stop instead of an empty brief.

A second, optional pause shows the search plan (titles, place, date range, target count) before any search. The user can approve, edit or cancel it; code checks every edit and sends a bad one back with the reason. It is on in the web app and off by default, so a clear request still goes straight through.

The agent also remembers. A currency the user names is saved in a LangGraph Store under their user id and used in their next run, and salaries are converted with that day's ECB rate, stated in the brief.

Every question and answer, every assumption and every widening of the search is listed in the brief's run notes, so the client can see what was decided on their behalf. In the web app, every headline number opens the postings behind it.

## Failure modes

| What goes wrong | What the agent does |
|---|---|
| Too few postings | Broadens twice (more titles and 120 days, then a wider location), then continues with a note that results are directional. Zero postings still gives an honest brief with no band and Low confidence. |
| Adzuna rate limit, timeout or server error | Up to 3 attempts with backoff and `Retry-After`; the error reaches the model as a tool message and the run notes. A per-run search budget protects the free quota. |
| Malformed model output | Retry with the error, then the fallback model, then a safe default (default plan, title-match relevance, plain template). |
| A batch too long for the model | Split in half once; a half that still fails is skipped and counted. |
| Prompt injection in postings | Posting text sits in escaped `<posting>` blocks, the analysis call has no tools, and answers are checked against the ids sent. |
| Exchange rate unavailable | Keeps the local currency and says why. |
| A run fails part way | The checkpoint keeps every finished step; Try again resumes from there. |
| Pay data that misleads | Predicted salaries excluded, periods converted and counted, outliers dropped, no band under 5 salaries. |

## Extras and how they map to the brief

The core (graph, pause, tools, structured brief) came first. On top of it:

- **Ad quality checks.** Rules in `analysis/seeker.py` count entry-level ads that ask for two or more years, ads that welcome freshers, ads older than 30 days, how many state pay, and phrases that job-scam advisories warn about (fees, deposits, WhatsApp or Telegram only). Each count carries posting ids. For a CSM this is ad quality next to competitors, which the assessment ties to the "Competitive" outlook ("pay and ad quality matter"). For students it answers the problems job-seeker surveys report most: ghost and stale ads, inflated experience asks, hidden pay and scams.
- **Skills gap.** In the browser, a pasted skill list is compared with the most-asked skills. It only reorders counts the brief already has.
- **Web app polish.** Light and dark themes, a CSS 3D hero and pointer-following card lights, written in the repo with no new dependency. They respect reduced motion and never change a number.

Known limits: Adzuna gives snippets, not full text, so rare skills are undercounted; the outlook reads demand only, with no candidate supply data.

## What's next

1. **Supply signal.** Add a candidate-side source so "Hard to fill" reflects people as well as ads.
2. **Trends.** Store each run's figures to show how a market moves week to week.
3. **Evaluation set.** A labelled set of postings to measure relevance and skill extraction, so prompt and model changes are judged by numbers.
4. **Full posting text.** Fetch full descriptions where terms allow, to fix skill undercounting.
5. **More sources.** A second jobs provider behind the same `JobsProvider` port, deduplicated across providers.
