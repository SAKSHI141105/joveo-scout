# Interview Notes

One entry per component: how to explain it in about 60 seconds. Updated with every feature. Starts with the design ideas you will be asked about most.

## The whole agent in 60 seconds

"It's a LangGraph StateGraph. A typed state object flows through small nodes, each doing one job: parse the request, check if it's clear, maybe pause to ask the user, plan a search, let the model call an Adzuna search tool, remove duplicates, check if there's enough data, maybe broaden, analyse postings in parallel batches, compute stats, write the brief. Every decision, like 'ask or skip' and 'enough or broaden', is a conditional edge in the graph, so you can see the routing in the diagram. A checkpointer saves state after every node, which is what lets the run pause for the user and resume later on the same thread. The key rule: Python computes every number, the LLM only does language work, and it writes the brief with placeholders that code fills in, so it can't invent figures."

## Why Python computes the numbers

"The rubric says every number must trace back to real postings. LLMs are bad at counting across hundreds of items and can make numbers up. So relevance and skill extraction are LLM jobs, but counting, medians, quartiles and shares are plain functions over posting ids, unit tested against hand-computed fixtures. Each insight carries the ids of the postings behind it, so the UI can show the evidence."

## interrupt() and Command(resume=...)

"`interrupt()` inside a node stops the graph and hands a payload, our questions, to the caller. The checkpointer saves the paused state under the thread id. When the user answers, we call the graph again with `Command(resume=answers)` and the same thread id. LangGraph reloads the checkpoint and re-runs the paused node from its first line; this time `interrupt()` returns the answers instead of pausing. Because the node re-runs, I keep anything with side effects out of it: questions are generated in the node before, `clarity_check`, and `ask_user` only calls `interrupt()`." Full hand trace with state at each step: `Architecture.md` section 9.

## Checkpointer

"After every node, LangGraph writes a snapshot of the state, keyed by thread id. MemorySaver keeps it in RAM, fine for tests. SqliteSaver writes it to a file, so a paused run survives a server restart. Swapping to Postgres for production is one line in the builder; no node changes."

## Send API

"When there are more than 200 postings, the conditional edge after the sufficiency check returns a list of `Send('analyse_batch', payload)` objects, one per batch. LangGraph runs those in parallel in the same step. Each batch node gets only its own payload. They all write to `batch_results`, which has an add reducer, so results are concatenated instead of overwritten. Then `merge_analysis` runs once." Full trace: `Architecture.md` section 10.

## Reducers

"A reducer says how to combine a node's update with the existing value. Most fields are overwritten. `postings`, `batch_results`, `run_notes` use `operator.add` so updates append; `messages` uses `add_messages`, which also handles ids. You need a reducer whenever two writes can land in the same step, like parallel batches."

## Tool calling

"The jobs API is a LangChain `@tool` bound to the model with `bind_tools`. The model gets the search plan and decides the queries: which title variant, which page, how many days back. A ToolNode executes the call. The tool puts the full postings straight into state and only returns a short summary to the model, so 50 job ads per call never flood the context window."

## Confidence thresholds

"High needs at least 30 postings and consistent evidence; Medium is 10 to 29, or 30+ but mixed; Low is under 10. Around 30 is where a median stops jumping when you add or remove one posting. Consistency depends on the insight: for salary, the middle 50% isn't wider than 60% of the median; for skills, the skill shows up in at least a quarter of postings; for demand, postings come from at least 5 different employers."

## Hiring outlook

"Code picks the label from demand signals: fresh volume, how many employers are hiring, how concentrated they are, how many ads stay open past 30 days, and pay spread. The LLM only writes the one-line reason. And I'm honest that it's demand-side only: Adzuna has no candidate supply data."

## Questions to expect, and short answers

- *Why not let the LLM write the whole brief?* Numbers would not be traceable or repeatable.
- *What if Adzuna rate-limits you live?* Backoff with Retry-After, then the tool tells the model and the run continues with what it has; run notes say what happened.
- *What if the user answers "any"?* One more narrower question, then proceed with a stated assumption.
- *Why Groq gpt-oss primary?* It was Gemini Flash at first, but the Gemini free tier returned 403 for my project and Groq retired Llama. gpt-oss-120b and 20b run on one free Groq key. Free gpt-oss-120b allows 8000 tokens a minute, so batches are 4000 tokens, one at a time, and a 413 splits the batch.
- *Why JSON schema mode, not tool calls?* On gpt-oss, tool-call output often failed with "Failed to parse tool call arguments as JSON" or called a tool that did not exist. Groq's JSON schema mode returns the object directly, and Pydantic still validates it.
- *What's the weakest part?* Adzuna gives snippets only, so skills are undercounted; and outlook has no supply side.

## Tooling (F0.1)

"The backend is a normal Python package under `backend/src/scout`, managed with uv, which pins every dependency in `uv.lock` so anyone gets the exact same versions. Ruff does linting and formatting, mypy runs in strict mode so type mistakes fail fast, pytest runs the tests. Pre-commit hooks stop three things before they ever reach git: secrets (detect-secrets), PDF files, because the assessment must never be committed, and em dashes, our house style. GitHub Actions runs the same checks on every push, so main always stays green."

## Config and logging (F0.2)

"All settings come from one Pydantic `Settings` class that reads `.env`. Keys are `SecretStr`, so printing the settings shows `**********` instead of the key. If a key is missing, the app stops at startup with a message naming the exact variable, rather than failing halfway through a run. Logs are JSON, one object per line, and every line carries the `run_id` and `thread_id` from Python `contextvars`, which follow each async task, so I can grep one run's whole story. Adzuna puts its key in the URL, so a redaction filter masks `app_key=` in every log line, and httpx request logging is turned down."

## State and graph wiring (F1.1)

"The whole graph is wired before any node does real work: every node exists as a stub, so I could test the edges first. Routing functions only read state. Nodes make the decisions using settings from the runtime context, for example `sufficiency_check` writes `sufficiency: "broaden"`, and the edge just follows it. That makes every route a pure function with a two-line test. Clients like Adzuna and the models come in through LangGraph's runtime context, not state, so they are never saved in a checkpoint and a paused run can resume with fresh clients or test fakes. The diagram in `docs/graph.mmd` is generated from the compiled graph, and a test fails if it drifts."

Example of the fan-out test: 450 postings with a batch size of 80 give six `Send` objects with 80, 80, 80, 80, 80 and 50 postings, each carrying only its own batch, not the whole state.

## Reliable structured output (F1.2)

"Every LLM call that must return a typed object goes through one function. It asks the model for structured output with `include_raw=True`, so a bad answer comes back as an error I can read, not a crash. If the answer fails validation, I send it back once with the exact Pydantic error, for example 'count: Input should be a valid integer'. If that fails too, or the provider is rate limited or down, the same two steps run on the fallback model. Only if all of that fails does it raise, and the node then degrades and writes a run note. When the fallback was used, the brief's run notes say so, so nothing is hidden."

Walkthrough: Gemini returns `count: "many"`, which fails validation. Try 2 sends the same messages plus "Problem: count, Input should be a valid integer". Gemini fixes it, result says attempts 2, model gemini. If Gemini had answered 429 instead, the provider client retries twice inside, then we move to Groq at once, and the result notes say "Used the fallback model groq... because the primary model failed (RateLimitError...)".

## Intake and clarity (F1.3)

"Two small LLM steps. Intake turns 'Engineer, Texas' into fields: role, location, country code, and only the seniority or work mode the user actually said. Clarity then asks one question: could a recruiter run a search from this and get one recognisable market? 'Data Analyst, Bangalore' yes; 'Engineer, Texas' no, because software and civil engineers are different markets. The model writes at most three questions with tap-able options, and it also writes how it would read the request if it had to go now. That second part is what lets the agent proceed honestly after two vague rounds: it records the assumption instead of asking forever."

Code, not the model, owns the hard rules: the 3-question cap, the 2-round limit, filling the currency from the country, and the location check. If the country isn't one Adzuna covers, it asks once for a supported location, then stops with a message listing the supported countries. If the model is down, intake falls back to splitting on the comma, and clarity treats the request as clear unless the role or location is missing, and says so in the notes.

## Pause and resume (F1.4)

"`ask_user` calls `interrupt()` with the questions. The graph saves a checkpoint and hands the questions back; the process can even exit. To continue, the caller sends `Command(resume={"answers": {...}})` on the same thread_id. LangGraph reloads the checkpoint and reruns `ask_user` from its first line, and this time `interrupt()` returns the answers. Because the node reruns, nothing with side effects sits before the `interrupt()` call."

Two details I hit while building it:
- The answers are wrapped in `{"answers": ...}`. LangGraph treats a dict passed to `resume` as a map from interrupt id to value, so an empty `{}` (the user skipped every question) would look like "no resume value" and the run would just pause again. The wrapper removes that ambiguity.
- The checkpointer's serializer has an allow-list of our Pydantic models. A checkpoint can only rebuild types we listed, which is safer if a database file is ever tampered with, and it silences LangGraph's warning about unregistered types.

The CLI uses the same `drive()` loop the tests use: stream node updates, and when the snapshot shows a pending interrupt, print the questions (a number picks an option), then resume. With SQLite, Ctrl+C at a question and `python -m scout resume <thread_id>` later picks up at the same question.

## Adzuna adapter (F1.5)

"Adzuna is behind a `JobsProvider` interface, so the graph never imports it. The adapter maps each result to our `Posting` model, including the `salary_is_predicted` flag: Adzuna sends it as the string '1' or '0', and when it's '1' the salary is Adzuna's own estimate, not the employer's, so we exclude it from salary stats later. Retries use tenacity: 3 attempts in total for 429, 5xx, timeouts and broken JSON, waiting for `Retry-After` when Adzuna sends it, otherwise 1s, 2s, 4s with jitter. Auth errors and bad requests fail at once, because retrying can't fix them. A per-run budget caps searches at 15."

One thing I was careful about: Adzuna puts the API key in the query string, so error messages never include the URL, and the log formatter masks `app_key=` anyway. The tests check the key never appears in an error.

The test fixture is labelled synthetic: I wrote it by hand in Adzuna's documented response shape because I had no key while building. It only tests field mapping; every sample and every number in a brief comes from real API runs.

## Search plan and the tool-calling fetch loop (F1.6)

"The jobs API is a real LangChain tool. `plan_search` asks the model for 2 to 5 title variants employers actually use, and code pins the parts the model must not change: the role stays first and the country always comes from the request. Then `fetch_agent` gets the plan and decides the searches itself: which title, which page, how far back. It can ask for several searches in one turn, and the ToolNode runs them in parallel."

The tool returns a `Command`, not a string. The `Command` puts the full 50 postings into graph state and gives the model only a short summary: returned, new to this run, total available, five sample titles, searches left. That keeps the model's context small and stops it from ever seeing whole job ads.

Guards I can point to in code:
- `fetch_agent` trims tool calls to whichever is smaller, the run budget (15) or the per-round cap (8), before they reach the ToolNode, so every tool call in the history always gets an answer and the model never sees a broken conversation.
- If the model never calls the tool, code searches page 1 of each planned title itself and says so in run notes.
- A rate limit or timeout comes back as a short error result and a `fetch_errors` entry; the loop carries on with what it has.

Walkthrough: the plan is ["Data Analyst", "BI Analyst"]. The model calls both on page 1. Results: 50 new of 120 available, and 20 new of 20. It then asks for page 2 of Data Analyst, gets 30 back with 0 new, and stops. State now has 100 raw postings, `fetch_calls` 3 and `volume_by_query` {data analyst: 120, bi analyst: 20}.

## Dedupe, sufficiency and the broaden loop (F2.1)

"Dedupe uses two keys. The provider id catches the same ad from overlapping pages. The second key, normalised title plus company plus location, catches the same ad reposted under a new id. I only apply the second key when there is a company, because two 'Welder' ads with no company could easily be two different jobs."

"Sufficiency is the second decision the brief asks for. A cheap title check counts postings whose title contains every word of one of the planned titles. Under 30, and with searches left, the agent broadens: first more titles and a longer date range, then a wider location, for example Shimla to Himachal Pradesh. After two tries it stops broadening and carries on with what it has, and the run notes say 'Only 3 postings with a matching title were found after 2 broader searches, so treat the results as directional.' A small honest brief beats an endless loop."

Each broaden adds a short message to the search agent's conversation with the new plan. That restarts its per-round search cap and tells it why it is searching again. If the location was widened, that goes into the assumptions, because the figures now describe a bigger area.

Searches default to the last 60 days, not 30, so the outlook can see which ads stay open past 30 days.

## Salary normalization (F2.2)

"Every posting gets one annual figure: the midpoint of min and max, or the single number given. A zero counts as missing, and a min above the max is swapped rather than thrown away."

"Adzuna fills in a predicted salary when the ad has none. Those are a model's guess, not what the employer said, so they count neither as disclosed nor in the median. The brief says how many were left out."

"The pay period is decided in a fixed order. If the model read an explicit period in the text, that wins. Next comes a strict text check: a period word only counts beside a number, like '45/hr' or '35k p.a.', so 'daily standups' or 'monthly reports' never turn a salary into a daily rate. Last comes a guess from the size of the number for that currency, for example under 200 US dollars is hourly. Every conversion and every guess is counted, so the brief can say 'two salaries were converted from hourly'."

"Median and the middle 50% use Python's statistics.quantiles with the inclusive method. Under 5 disclosed salaries there is no band at all, only the lowest and highest figure, because a median of three ads is not a market rate. Values more than five times away from the median are dropped and counted, which catches a one-rupee typo or a figure with extra zeros."

## Skill canonicalization (F2.3)

"The model copies skills as the posting writes them, so one market can list 'Postgres', 'PostgreSQL' and 'psql'. Code fixes that in three steps. First a plain cleanup: lowercase, single spaces, wrapping punctuation removed, while names like C++, C# and .NET keep their symbols. Then a fixed alias map for the common cases. Whatever is still unknown goes to the model once, as a list, and it may only group strings from that list. If it invents a name or picks a label that is not one of its own variants, that group is ignored."

"Counting is per posting, not per mention. A posting that says SQL three times counts once, so a share reads as 'asked for in 75% of postings'. The list is sorted by count, then name, so the same postings always give the same order. Each skill keeps the ids of the postings that asked for it, which is how anyone can check a number against the source."

## Stats, confidence and outlook (F2.4)

"Every threshold lives in settings, so after real runs I can tune them without touching code. Each one has a unit test right on its edge: 9 postings is Low, 10 is Medium, 30 is High only if the signal is consistent."

"Consistency means different things per insight. A salary band is consistent when the middle 50% is not wider than 60% of the median. A skill is consistent when at least a quarter of postings ask for it. Demand is consistent with at least 5 employers, because one company posting 40 ads is a single hiring drive, not a market."

"The outlook is one label from three rules checked in order, so it can never return two. I made one change to my own rule while testing: a high volume of fresh ads only counts as Competitive if it comes from at least 5 employers. Otherwise one company flooding the board would look like a hot market."

"Recency shares are over postings that carry a date. An undated ad is left out rather than guessed. Every figure keeps its posting ids, so the UI can show which ads a number came from."

## Batched analysis with Send, and the merge (F2.5)

"After the sufficiency check the router returns one Send per batch. With the default budget a batch is 80 postings, so 250 postings become four tasks that run in the same step. Each task sees only its own payload: the role and its postings, never the whole state. Results land in a list with an add reducer, so parallel writes cannot overwrite each other. A run setting caps how many run at once, 2 by default, to stay inside free-tier rate limits."

"I test that the fan-out is harmless: the same model answers, split into four batches or given as one, merge to exactly the same result."

"Failures shrink the analysis instead of ending it. A batch that fails is retried once as two halves, because the usual cause is a batch too long for the model. A half that still fails is skipped and the brief says how many postings were left out. If every batch fails, relevance falls back to the title check and the brief says skills are missing."

"Posting text is employer-written, so it is untrusted. It goes inside posting blocks with angle brackets escaped, so a snippet cannot close its block and pretend to be a new posting or an instruction. The model's answer is checked against the ids we sent, so an invented id is dropped. And the analysis call has no tools at all, so even a model that fell for an injection could only return wrong labels, which the schema limits."

"The skill merge sends only spellings the alias map does not know, usually a short list, and trusts only groups made of strings it sent."

## The brief, the number checks and the outputs (F2.6)

"Code decides what the brief can say before any wording is written: which insights exist, the confidence of each, how many postings sit behind it and which ones. The model gets that plan with every figure already formatted, like '₹9 lakh' or '42%', each under a placeholder name. It writes sentences with {salary_median}, never the number itself."

"Then code checks the draft. Any digit typed outside a placeholder, any placeholder it was not given, a stray brace, a summary that is not 2 to 3 sentences, a missing or invented insight, a title that was not seen in real postings, or a number in the outlook reason, and the draft is rejected. The reasons go back to the model once. If the second draft fails too, a plain template is used and the run notes say so. So the brief can be dull in the worst case, but it can never contain a number that did not come from the postings."

"The outlook label never comes from the model. Code picks it, and the model only explains it in one line."

"A run saves four files in out/<thread id>: brief.json, brief.md, questions.json with the questions and answers, and postings.json with the postings behind the figures. Every insight's evidence ids are in postings.json, so anyone can check a number by hand."

"When nothing is found, the brief still comes out, says so plainly, gives no salary band and marks the outlook Low confidence. When the run stops early, for example a country the job board does not cover, the Markdown explains why instead of failing."

## The web API and live progress (E1)

"The API is a thin layer over the same graph the command line uses. POST /api/runs starts a run and answers with a stream of server-sent events: run_started with the thread id, then one plain line per finished step, each search the agent makes, and finally either the questions it needs answered or the finished brief. POST /api/runs/{id}/resume sends the answers and streams the rest."

"I stream over POST and read it with fetch, not EventSource, because EventSource can only do GET and the request belongs in a body."

"Two guards keep it honest. A run that is already moving, or one with no question pending, refuses a resume with 409, and a resume can name the question id it answers, so an old browser tab cannot answer a question that was already answered. A failure inside the graph becomes an error event instead of a broken connection, and a heartbeat goes out after 15 quiet seconds so a proxy does not close a slow run."

"Each request builds fresh clients, so the per-run limit on job searches starts at zero every time. Missing keys come back as a 503 that names the key, before any stream starts."

## Plan approval, the second pause (E3)

"With approval on, the run stops after planning and shows the search plan: the job titles, the place, how far back to look and how many postings to aim for. The user can approve it, edit it or cancel. Cancel ends the run before a single search, and the brief says why."

"Edits are checked by code. Titles are tidied and deduplicated, at most five, the date range stays within 1 to 120 days, and the country cannot change, because the country decides which job board is searched. A bad edit comes back with the reason in plain words and the plan as it was."

"The retry is a second interrupt() inside the same node. On resume LangGraph replays the earlier answers in order, so the node has no side effects before its interrupts. After three bad edits it keeps the last good plan and says so in the run notes, so a run can never get stuck at this step."

"It is off by default, because the brief wants a clear request to go straight through. The web page turns it on."

## Long-term memory with a Store (E5)

"The checkpointer remembers one run. The Store remembers a person across runs. When someone with a user id says 'salaries in USD', finalize saves that under their id, and their next run reads it in intake and shows salaries in USD, with a line in the assumptions saying it came from an earlier choice. A currency named in the request always beats the remembered one."

"Runs without a user id never touch memory. Otherwise every anonymous visitor to the deployed site would share one preference."

"The Store sits in its own SQLite file, so a long run holding the checkpointer's connection never blocks a preferences read. Swapping both for Postgres is a change in one builder function."

## Currency conversion (E6)

"Adzuna gives salaries in the country's own currency. If the user asked for another one, by name or through memory, compute_stats asks Frankfurter for the European Central Bank's daily rate and multiplies every money figure by it. Counts and shares do not change. The assumptions say the exact rate and the date it was published, so anyone can redo the sum."

"It is one free call with no key, cached for the process, with one retry. If it fails, the brief keeps the local currency and the run notes say why. A missing exchange rate never stops a brief."

"Conversion happens on the summary figures only. postings.json keeps each posting's own salary in its own currency, and the notes say so, so the evidence still matches the job board."

## The web app (E2)

"The page is a thin client. It posts the request, reads the server-sent events with fetch, and feeds each event into one pure reducer that holds the whole run: the steps done, the searches the model chose, the pending question or plan, the brief or the error. Because the reducer is pure, the tests replay event lists through it without a browser."

"The two pauses look different on purpose. Questions come as option chips that are real radio buttons, so arrow keys and screen readers work for free, with an Other box for free text. The plan comes as a short summary with Looks good, Edit plan and Cancel run. A bad edit comes back from the server with the reason, shown above the plan."

"Every headline number and every 'Based on N postings' link opens a drawer with the actual postings behind it, fetched by id from the run's state. Confidence is a text badge next to each finding, never only a colour. If a run fails part way, Try again resumes it from its last checkpoint instead of starting over."

"I skipped shadcn/ui and wrote the few components by hand. The page needs a drawer, chips and a few cards, and that kept the dependency list to Next, React and Tailwind."

## Deploy (E4)

"The API ships as one small Docker image: Python 3.12 slim, dependencies installed by uv from the lock file, running as a non-root user. Render builds it from render.yaml, and the keys are entered in Render's dashboard, never in the repo. The web app goes on Vercel with one setting, the API's address."

"The free tiers shape the demo. Render sleeps when idle, so the page tells the user it is waking the server if the first event takes more than a few seconds. Its disk is temporary, so a paused run does not survive a redeploy there. Locally, docker compose keeps both in a volume. The fix for production is Postgres for the checkpointer and the store, which is a change in one builder function."

## Ad quality and job seeker checks (E7)

"Surveys of job seekers keep naming the same problems: ads that look abandoned, entry-level roles asking for years of experience, hidden pay and scam ads that ask for a fee. I added checks for the ones the posting data can actually support. They are plain rules in `analysis/seeker.py`, not the model, so each count is a list of posting ids you can open."

"They serve the CSM too. The Competitive outlook says ad quality matters, and these counts show where the client's ad can stand out: state the pay, be honest about experience, keep it fresh."

"The skills gap runs in the browser. It compares a pasted list with the most-asked skills, using a short alias table, and only reorders counts the brief already has."

"The visual extras, themes, a CSS 3D hero and pointer lights, are my own code. React Bits uses MIT plus Commons Clause and the Spline runtime has no open source licence on npm, so I kept to the free and open source rule and wrote small equivalents instead."
