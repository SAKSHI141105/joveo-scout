# Demo script (about 2 minutes 45 seconds)

Have two terminals open in `backend/`, the README on screen, and `samples/` ready as a backup if the live APIs are slow.

## 0:00 to 0:20. The problem

"A CSM gets a request like 'we need data analysts in Bangalore' and needs to tell the client what that market looks like: how many roles, what they pay, which skills matter, how hard it will be. This agent does that from live job postings in about a minute, and every number in its brief can be traced to the postings behind it."

## 0:20 to 1:00. A clear request

Run:

```bash
uv run python -m scout run "Data Analyst, Bangalore"
```

While it runs, point at the node names scrolling by:

"It parses the request and decides it is clear, so it asks nothing. It plans a few title variants and the model calls the Adzuna search tool itself. The tool hands the model a one-line summary, and the full postings go straight into state, so the prompt stays small. Then it removes duplicates, checks there are enough postings, and reads them in parallel batches."

Open `out/<thread>/brief.md` and scroll through the five sections:

"Summary, insights with a confidence tag and the number of postings behind each, a recommended title, salary band and top skills, one hiring outlook with a reason, and run notes listing the searches and any assumptions."

## 1:00 to 1:40. A vague request

Run:

```bash
uv run python -m scout run "Engineer, Texas"
```

"This one is ambiguous, so the graph pauses with an interrupt and asks." Answer the questions, for example "Software" and "Austin".

"The pause is a real checkpoint. If I press Ctrl+C here, `scout resume` with the thread id picks it up later. The answers end up in the run notes, so the client sees what was decided for them."

## 1:40 to 2:20. Why the numbers can be trusted

Open `brief.json` next to `postings.json`.

"The model never types a number. It writes placeholders like `{salary_median}`, and a validator rejects any digit it types, regenerates once, then falls back to a plain template. Salaries the job board only estimated are excluded, hourly and monthly pay is converted and counted, and there is no band under 5 disclosed salaries. Each insight carries its posting ids, and here they are in `postings.json`."

## 2:20 to 2:45. Failure handling and close

"If data is thin, it broadens twice and then says the result is directional rather than looping. If Adzuna or the model fails, it retries, falls back and notes it. Everything runs on free tiers, and 300 tests cover the edge cases without calling a live API. Next I would add a candidate supply source so the outlook reflects people, not only ads."
