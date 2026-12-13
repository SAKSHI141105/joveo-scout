# Samples

Each folder is the saved output of one real run against the live Adzuna API and a live language model. Nothing here is edited by hand.

| Folder | Request | What it shows |
|---|---|---|
| `clear-data-analyst-bangalore/` | `Data Analyst, Bangalore` | A clear request: no questions, straight to the brief. |
| `ambiguous-engineer-texas/` | `Engineer, Texas` | A vague request: the agent pauses with questions, then resumes. |

Each folder holds:

- `brief.md` and `brief.json`: the brief.
- `questions.json`: the questions asked and the answers given (an empty list for the clear request).
- `postings.json`: the relevant postings behind the figures, so every number can be checked by its posting ids.

To produce them again, from `backend/` with keys in `.env`:

```bash
uv run python -m scout run "Data Analyst, Bangalore" --out ../samples/clear-data-analyst-bangalore
uv run python -m scout run "Engineer, Texas" --out ../samples/ambiguous-engineer-texas
```

Job postings change daily, so a new run gives different figures.
