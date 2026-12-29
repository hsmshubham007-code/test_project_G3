# Support Assistant

Ask a question in plain English. The agent checks the database, the policy
documents, or both — whichever the question needs — and answers.

It works like this: the model picks a tool, our code runs it, the result
goes back to the model, and that repeats (max 6 rounds) until it can
answer. Every run is logged in `logs/`, step by step.

The three tools are `inspect_schema` (what's in the database),
`run_sql_readonly` (ask the database a SELECT question), and
`search_policies` (find the relevant bit of the policy documents).

## Quick start

You need Python 3.12 and a Groq API key. From a fresh clone (PowerShell):

```powershell
git clone https://github.com/hsmshubham007-code/test_project_G3.git
cd test_project_G3

py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt

Copy-Item .env.example .env
# now open .env and put your real Groq key in place of GROQ_API_KEY
```

On macOS/Linux, activate with `source .venv/bin/activate` instead.

That's all. The database and policy PDF are already in `data/`.

Settings live in `.env`. The ones that matter:

| Variable | What it is | Default |
|---|---|---|
| `GROQ_API_KEY` | your Groq key (live runs need it; tests don't) | — |
| `GROQ_MODEL` | which Groq model to use | see `.env.example` |
| `DB_PATH` | database file | `data/ecommerce-sales-v1.0.2.sqlite` |
| `POLICY_DIR` | policy documents folder | `data/policies/` |
| `MAX_ITERATIONS` | max agent steps per question | `6` |
| `QUESTION_SET_PATH` | questions file for evaluation | `evaluation_questions_24.csv` |

## Ask a question

```powershell
python main.py "How many orders were partially refunded?"   # one question
python main.py                                              # keep asking, type quit to leave
python -m src.agent "Can customer C000001 get a refund?"    # same thing, with options like --max-iterations
streamlit run app.py                                        # web version
```

Each run prints the answer, which tools it used, and where its log file is.

## Run the evaluation

```powershell
python -m evals.evaluate            # all 24 questions, live model
python -m evals.evaluate --limit 3  # just the first 3
```

It marks two things per question: did the agent use the right tool(s), and
was the answer right? (Every ID/number from the expected answer must show
up, plus most of its wording. No judge model — same answers, same marks.)

Results go to `evals/report.md` and `evals/results.json`.

Last live run: **correct tool 19/24 · correct answer 15/24**.
The weak spot is the "neither" questions (no lookup needed) — the agent
still calls a tool there. Two runs also died on Groq rate limits (429),
which the report marks as `error`, so a re-run can shift slightly.

This uses real Groq calls, so it needs the key in `.env`.

## Run the tests

No key needed. The model is faked in tests, so they run offline.

```powershell
$env:PYTHONPATH=(Get-Location).Path
python -m unittest discover -s tests -v
```

32 tests. They cover the tools, the SQL safety checks, the agent loop, and
the evaluation scoring.

## How it works

- **Loop:** model picks a tool → code runs it → result goes back as an
  observation → repeat until the model answers, or 6 steps are used up.
  Failures (bad SQL, no hits) go back as observations too, so the model
  can fix its next move instead of crashing.
- **SQL safety:** the query is checked before it runs — one SELECT only,
  known tables only, capped at 100 rows, 5-second timeout, on a read-only
  connection. Anything else is rejected and never reaches the database.
- **Policy search:** files are split into small passages and ranked with
  simple keyword scoring (TF-IDF). Hits come back with the file they came
  from, so answers can cite them.
- **Logging:** one JSONL file per run in `logs/` — question, each tool
  call with its arguments, each result, final answer.

More detail: `docs/ARCHITECTURE.md` (the design) and
`docs/schema.md` (the database).

## Folders

```
main.py / app.py     ways to run it (terminal / web)
src/agent/           the loop and the model connection
src/tools/           inspect_schema, run_sql_readonly, search_policies
src/safety/          SQL checks
src/database/        read-only database connection
src/policy/          loading and searching the policy files
src/logging/         run logs
evals/               the 24-question evaluation + its report
data/                database + policy documents
prompts/             what the model is told before it starts
tests/               test suite
logs/                run logs (created as you go, not committed)
```

## If something goes wrong

- **`pip install requirements.txt` says no distribution found** — you
  dropped the flag. It's `pip install -r requirements.txt`.
- **Module not found** — you're probably not in the venv. Activate
  `.venv` (check the prompt shows `(.venv)`), reinstall, and create only
  that one environment folder.
- **`GROQ_API_KEY is not set`** — copy `.env.example` to `.env` and fill
  in a real key.
- **Policy search finds nothing** — make sure the files are in
  `data/policies/` and try the policy's own wording; the search matches
  keywords, not meanings.
- **Weird characters crash the terminal** — fixed in `main.py` and the
  CLI by forcing UTF-8 output. Reopen the terminal if an old one misbehaves.

## Limits, honestly

- No check before expensive queries — the 100-row cap and timeout are the only brakes.
- Policy search is keyword-based, so heavy paraphrases can miss.
- Answer scoring is word overlap + facts, not real understanding.
