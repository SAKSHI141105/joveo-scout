# Software Engineer in Dallas, Texas

_Market brief from live job postings, 14 Dec 2026, 14:14 UTC._

## Summary

Dallas shows strong demand for Software Engineers with 124 open roles across many employers. Hiring teams should expect a competitive talent pool and act quickly to secure candidates.

## Insights

- **Demand:** There are 124 active Software Engineer postings in Dallas, posted by 82 employers, with Elastic accounting for 7% of them. _High confidence, 124 postings._
- **Demand:** Most postings are recent, with 79% added in the last month and a median age of 10 days, while 21% are older. _High confidence, 124 postings._
- **Pay:** Only a minority of listings disclose salary, with 17% doing so, and the disclosed median salary is $169,000. _Medium confidence, 19 postings._
- **Skills:** Key skills in demand include Full Stack (10%), AI (9%), and AWS (6%). _Medium confidence, 124 postings._
- **Experience:** Senior‑level roles dominate, representing 58% of the demand. _High confidence, 62 postings._

## Recommendations

- **Job title:** Software Engineer
- **Salary band:** $137,500 to $204,000 a year, the middle 50% of disclosed salaries, from the 25th to the 75th percentile
- **Lead the job description with:** Full Stack, AI, AWS, full-stack, Java

## Hiring outlook

**Competitive** (High confidence). A wide range of companies are actively seeking candidates, making the market highly competitive.

_Based on demand only: job ads show how many employers are hiring, not how many people are available._

## Ad quality checks

_Rule-based counts over the ad text Adzuna returns, which is a short extract, so these are a floor. Useful when writing the client's ad, and for job seekers._

- **Pay shown:** 17% of 124 postings state a salary. 103 more show only an estimate from the job board.
- **Experience stated:** 13 of 124 postings name the years of experience they want.
  - 0 to 1 years: 2 postings
  - 2 to 4 years: 3 postings
  - 5 or more years: 8 postings
- **Open to freshers:** 4 postings say so in the ad (3%).
- **Entry-level ads asking for 2 or more years:** 1 of 6 postings with an entry-level title or seniority.
- **Older than 30 days:** 26 postings, which may already be filled.
- **Scam warning signs:** none found in the ad text.

## Run notes

**Questions asked**

- Which type of engineer are you looking to hire?: Software Engineer
- Which city or region in Texas should the role be based in?: Dallas

**Postings**

- Fetched: 164
- Unique after removing duplicates: 139
- Analysed: 139
- Relevant to the role: 124

**Searches**

- Software Engineer | Dallas, Texas | page 1 | last 60 days
- Software Developer | Dallas, Texas | page 1 | last 60 days
- Software Engineer (Backend) | Dallas, Texas | page 1 | last 60 days
- Software Engineer (Full Stack) | Dallas, Texas | page 1 | last 60 days

**Assumptions**

- Interpreted 'Engineer' as 'Software Engineer' based on the provided answer.
- Interpreted 'Texas' as the city 'Dallas, Texas' based on the provided answer.

**Caveats**

- Used the fallback model groq:openai/gpt-oss-20b for intake because the primary model failed (groq:openai/gpt-oss-120b: BadRequestError: Error code: 400 - {'error': {'message': "Tool call validation failed: tool call validation failed: attempted to call tool 'ParseRequest' which was not in request.tools", 'type': 'invalid_request_error', 'code': 'tool_use_failed', 'failed_generation': '{"name": "ParseRequest", "arguments": {\n "role": "Engineer",\n "location": "Texas",\n "country_code": "us",\n "seniority": null,\n "work_mode": null,\n "currency": null\n}}'}}).
- Skill spellings were merged with a fixed list only, because the language model was unavailable for that step.
- Removed 25 duplicate postings.
- 103 postings showed only a salary estimated by the job board, so they were left out of pay figures.
- 2 salaries far from the rest were left out as likely errors.
- Skills come from the short posting text the job board provides, so less common skills may be undercounted.
