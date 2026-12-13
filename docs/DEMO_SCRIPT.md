# Demo script (about 2 minutes 45 seconds)

Have the web app open (deployed, or `docker compose up` locally), a terminal in `backend/` as a backup, and `samples/` ready in case the live APIs are slow.

## 0:00 to 0:20. The problem

"A CSM gets a request like 'we need data analysts in Bangalore' and needs to tell the client what that market looks like: how many roles, what they pay, which skills matter, how hard it will be. This agent does that from live job postings in about a minute, and every number in its brief can be traced to the postings behind it."

## 0:20 to 1:05. A clear request

Type "Data Analyst, Bangalore" and press Scout it. Keep "Review the search plan" ticked.

"It reads the request and decides it is clear, so it asks nothing. It shows me the search plan first: the title variants it wants to try, the place and the date range. I could edit it, but it looks good."

Press Looks good. Point at the progress list:

"Now the model calls the Adzuna search tool itself. These chips are the searches it chose. The tool hands the model a one-line summary, and the full postings go straight into state, so the prompt stays small. Then it removes duplicates, checks there are enough postings, and reads them in parallel batches."

When the brief appears:

"One hiring outlook with its reason, the headline numbers with a confidence badge each, insights with how many postings sit behind them, and recommendations."

Click the median salary tile: "Every number opens the actual postings behind it."

## 1:05 to 1:45. A vague request

Press New run, type "Engineer, Texas".

"This one is ambiguous, so the graph pauses with an interrupt and asks." Pick Software, and Austin.

"The pause is a real checkpoint saved in SQLite. The run could wait here for a day and carry on. The answers end up in the run notes, so the client sees what was decided for them."

## 1:45 to 2:20. Why the numbers can be trusted

Open Run notes, then download the JSON.

"The model never types a number. It writes placeholders like salary_median, and a validator rejects any digit it types, regenerates once, then falls back to a plain template. Salaries the job board only estimated are excluded, hourly and monthly pay is converted and counted, and there is no band under 5 disclosed salaries. If I ask for salaries in USD, it converts with that day's ECB rate, says so here, and remembers my choice next time."

## 2:20 to 2:45. Failure handling and close

"If data is thin, it broadens twice and then says the result is directional rather than looping. If Adzuna or the model fails, it retries, falls back and notes it, and a failed run resumes from its last step. Everything runs on free tiers, and almost 400 tests cover the edge cases without calling a live API. Next I would add a candidate supply source so the outlook reflects people, not only ads."
