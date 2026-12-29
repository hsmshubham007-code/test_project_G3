# Architecture — Support Assistant Agent (DB + Policy Documents)

Status: **architecture only — no application code yet.** Implementation waits for the
owner's explicit `[APPROVE]`.

## 1. Goal

A support team has two sources of truth:

1. A SQLite database of orders and customers
   (`ecommerce-sales-v1.0.2.sqlite` — 6 tables, 472,035 rows).
2. A folder of policy documents.

Mixed questions arrive together. Some need the database, some need policy text,
some need both. **One agent must decide automatically which source(s) to use** —
the user never chooses the source.

The agent:

- has **at least three tools** (SQL, policy search, schema inspection),
- runs a **bounded tool-calling loop** (model picks tool → code runs it →
  observation returns → loop continues until it can answer),
- **logs every step of every run** (tool chosen, arguments, what came back),
- is scored on the **24 provided questions** by (a) correct tool choice and
  (b) correct answer,
- ships with a README that runs the agent and the evaluation **from a clean clone**.

## 2. Inspiration taken (not copied blindly)

| Source repo | What we take |
|---|---|
| `text_to_SQL` (Chinook, Streamlit) | ReAct-style agent loop with tool observations; SQLGlot validation before execution; read-only connection; 100-row cap; 5-second timeout; preview/confirmation mindset; golden-set evaluation idea; tests with mocked model (no live API in tests) |
| `role-b-test` (Role B data service) | Layered packages (`database / generator / safety`); **table whitelist** validation; EXPLAIN-with-authorizer compile check idea; dual read-only (`mode=ro` + `PRAGMA query_only` verified); fixed request/response contract thinking; `.env.example` discipline; unittest-style component tests |

Deliberate differences from both: this build is **CLI-first** (agent runner +
evaluation runner), because the deliverables are the logged agent and the
24-question score report — not a dashboard. A thin UI can be added later behind
the same tool/agent layer without touching the core.

## 3. System overview

```mermaid
flowchart TD
    U[User / Evaluation harness<br/>24 questions] --> L[Agent loop<br/>bounded iterations]
    L --> M[LLM<br/>Groq, temperature 0]
    M -->|tool call| D{Dispatcher}
    D --> T3[Tool 3: inspect_schema]
    D --> T1[Tool 1: run_sql_readonly]
    D --> T2[Tool 2: search_policies]
    T3 --> DB[(SQLite DB<br/>ecommerce-sales<br/>mode=ro)]
    T1 --> DB
    T2 --> P[(Policy corpus<br/>chunked passages)]
    T3 -->|observation| L
    T1 -->|observation| L
    T2 -->|observation| L
    L -->|final answer| A[Answer + citations<br/>to user]
    L --> LOG[(Run log<br/>every step, JSONL)]
    A --> E{Evaluation<br/>24 questions}
    E --> R[Report:<br/>correct-tool count<br/>correct-answer count]
```

Design rule: **the model only *decides*; our code is the only thing that
*touches* data.** Tools are plain functions with typed inputs/outputs; the
agent loop and dispatcher own control flow, iteration caps, and logging.

## 4. The three tools (minimum)

Exactly these three core tools first — extra tools would blur tool-choice
scoring. The set intentionally includes `inspect_schema` so the model can
discover the DB instead of guessing tables/columns.

### Tool 1 — `run_sql_readonly` (database lookup)

- **Argument:** `sql` (string, single statement).
- **Behaviour:** validate → execute read-only → return columns + rows.
- **Safety layers (all must pass before execution):**
  1. Non-empty, parseable by SQLGlot (SQLite dialect).
  2. Exactly **one** statement; only `SELECT`/`UNION` (and set ops) allowed.
     Anything else (INSERT/UPDATE/DELETE/DROP/CREATE/ALTER/PRAGMA/ATTACH/…)
     is **rejected before it ever executes** and returned to the model as an
     error observation so it can correct itself within the loop cap.
  3. AST walk rejects nested forbidden constructs and dangerous functions
     (`load_extension`, …); `SELECT … INTO` rejected.
  4. Referenced tables must be in the whitelist (the 6 DB tables; CTE names
     allowed; `sqlite_*` / `pragma_*` blocked).
  5. Row cap: missing `LIMIT` → add `LIMIT 100`; larger `LIMIT` → cap at 100.
  6. Connection opened `mode=ro` URI **and** `PRAGMA query_only = ON`
     (verified) — OS/VFS-level read-only, not just convention.
  7. 5-second execution timeout (progress-handler deadline).
- **Returns:** `{columns, rows, row_count, sql}` (rows as lists, JSON-safe),
  or a structured error the loop can act on.

### Tool 2 — `search_policies` (policy text)

- **Argument:** `query` (string), optional `top_k` (default 5, max ~10).
- **Behaviour:** rank policy chunks against the query, return the most
  relevant **passages with provenance** (source file, heading/section when
  available, chunk id) so answers can cite policy text.
- **Retrieval (v1, offline, no API cost):** TF-IDF cosine over chunks
  (scikit-learn) — deterministic, works from a clean clone, no embeddings
  service required. The retriever sits behind an interface so a model-based
  retriever can replace it later without changing the tool contract.
- **Ingestion:** folder scan → text extraction (`.md`/`.txt` natively;
  `.pdf` via a light parser if present in the provided folder) → chunking by
  heading/paragraph (~300–600 words, small overlap) → index built at startup
  (corpus is small; no persistent vector DB needed for v1).
- **Returns:** `{passages: [{text, source, chunk_id, score}], query}`.
  Empty/no-match is a valid result, stated as such — never fabricated text.

### Tool 3 — `inspect_schema` (schema discovery)

- **Argument:** optional `table_name`.
- **Behaviour:** no argument → list all tables with columns, types, and row
  counts; with a table → that table's columns (`PRAGMA table_info`), foreign
  keys (`PRAGMA foreign_key_list`), row count, and (where useful) a few
  distinct values for low-cardinality status/category columns.
- **Returns:** compact JSON schema the model can join on.
- **Important DB fact:** this database declares **no PK/FK constraints**
  (all IDs are plain `TEXT`), so inferred relationships must be documented
  in `docs/DB_SCHEMA.md` and included in the agent's system context:
  `orders.customer_id → customers`, `order_items.order_id → orders`,
  `order_items.product_id → products`, `payments.order_id → orders`,
  `refunds.payment_id/order_id → payments/orders`.

## 5. Agent loop

```
state: messages = [system prompt (tools described, routing guidance,
                   "use both sources when the question needs both",
                   "never invent data; if sources don't answer, say so")]
       steps_used = 0
loop while steps_used < MAX_ITERATIONS (default 6):
    response = LLM(messages, tools=[inspect_schema, run_sql_readonly, search_policies])
    log step(response)                      # every step, see §6
    if response is a final answer (no tool call):
        return answer
    for each tool call in response:
        observation = dispatch(tool, args)  # errors become observations, not crashes
        log observation
        messages.append(observation)
    steps_used += 1
# cap hit:
log loop_cap_reached
return best-effort answer explicitly stating the limit was reached / sources insufficient
```

Rules:

- **Cap:** `MAX_ITERATIONS` (default 6, env-overridable). The loop cannot run
  away; hitting the cap is a logged, terminal outcome — not silent truncation.
- **Errors are observations:** invalid SQL, unknown table, empty policy search
  go back to the model so it can retry *within* the cap (bounded correction,
  one of the `text_to_SQL` patterns).
- **Routing is emergent, not hard-coded:** the system prompt teaches the
  policy — DB facts (counts, totals, statuses) → SQL/schema tools; policy
  rules/wording → policy search; entitlement-style questions ("can this
  customer do X?") → both. Tool-choice accuracy on the 24 questions is how
  we measure whether this works.
- **Faithfulness:** final answers must ground claims in observations; policy
  claims cite source file/chunk; if a needed source lacks the answer, the
  agent says so rather than inventing it.

## 6. Logging (every step of every run)

One append-only **JSONL log per run** under `logs/` (plus a run summary line
in the evaluation report). Every entry carries: `run_id`, timestamp,
`step_index`.

| Entry type | Captured fields |
|---|---|
| `question` | run start, the question text |
| `tool_call` | chosen tool name, exact arguments |
| `observation` | what came back: columns/rows (row-capped, size-bounded), passages with sources, schema payload, or structured error |
| `final_answer` | answer text, tools used (ordered, de-duplicated), steps taken, stop reason (`answered` / `loop_cap` / `error`) |

This log is the audit trail for scoring: tool correctness is read from the
logged tool calls, not from memory.

## 7. Evaluation — the 24 questions

- **Input:** the provided test set (24 questions). Expected adapter format per
  question: `id`, `question`, `expected_tools` (e.g. `["run_sql_readonly"]`,
  `["search_policies"]`, or both), `expected_answer` (+ match type where the
  set provides one). If the provided format differs, an adapter maps it into
  this shape — the scorer itself stays format-agnostic.
- **Run:** each question goes through the *same* agent loop (same cap, same
  tools, fresh run log per question).
- **Tool score:** predicted tool **set** (from the run log) vs `expected_tools`.
  Primary metric: exact set match. Report also per-category breakdown
  (DB-only / policy-only / both).
- **Answer score:** per-question check — exact / contains / numeric-with-
  tolerance, normalised (case, whitespace, number formatting), depending on
  what the test set specifies. No LLM judge in v1 (deterministic, reproducible).
- **Report (`evals/report.md` + machine-readable `results.json`):**
  - `Correct tool: X / 24`
  - `Correct answer: Y / 24`
  - per-question table: id, category, expected vs chosen tools, expected vs
    got answer, pass/fail per dimension, log file reference.
- **Failure taxonomy (lightweight):** wrong-tool, right-tool-wrong-SQL,
  right-tool-no-result, policy-not-found, loop-cap, answer-format — tallied
  in the report so failures are actionable.

## 8. Proposed file layout (clean-clone friendly)

```
.
├── README.md                  # run agent + evaluation from a clean clone
├── requirements.txt
├── .env.example               # GROQ_API_KEY, GROQ_MODEL, DB_PATH,
│                              # POLICY_DIR, MAX_ITERATIONS, QUESTION_SET_PATH
├── data/
│   ├── ecommerce-sales-v1.0.2.sqlite
│   └── policies/              # provided policy documents live here
├── docs/
│   ├── ARCHITECTURE.md        # this file
│   └── DB_SCHEMA.md           # 6 tables, columns, inferred relationships,
│                              # revenue/status definitions (pinned down, not guessed)
├── prompts/
│   └── system_prompt.txt      # tool descriptions + routing/faithfulness rules
├── src/
│   ├── config.py              # env/path resolution (same spirit as role-b-test)
│   ├── tools/
│   │   ├── schema_tool.py     # Tool 3
│   │   ├── sql_tool.py        # Tool 1 entry point
│   │   └── policy_tool.py     # Tool 2 entry point
│   ├── database/
│   │   └── connection.py      # read-only connection (mode=ro + query_only)
│   ├── safety/
│   │   └── validator.py       # SQLGlot validation, whitelist, row cap
│   ├── policy/
│   │   ├── ingest.py          # load + chunk policy folder
│   │   └── retriever.py       # TF-IDF ranking interface
│   ├── agent/
│   │   └── loop.py            # bounded loop, dispatch, stop conditions
│   └── logging/
│       └── run_log.py         # JSONL step logger
├── evals/
│   ├── questions.json         # the provided 24-question set (as given)
│   ├── evaluate.py            # runner + scorer + report writer
│   └── report.md / results.json   # generated
├── tests/
│   ├── test_sql_safety.py     # non-SELECT rejected pre-execution, caps, whitelist
│   ├── test_schema_tool.py
│   ├── test_policy_search.py
│   ├── test_agent_loop.py     # mocked model: routing, cap, error-as-observation
│   └── test_evaluate_scoring.py
└── logs/                      # generated run logs (git-ignored)
```

Entry points (documented in README): one command to ask a single question
interactively/at the CLI, one command to run the full 24-question evaluation.

## 9. Configuration

All via `.env` (see `.env.example`), never hardcoded, secrets never committed:

| Var | Purpose | Default |
|---|---|---|
| `GROQ_API_KEY` | LLM access | — (required for live runs) |
| `GROQ_MODEL` | model id | from inspiration repos' practice; confirmed at build time |
| `DB_PATH` | SQLite file | `data/ecommerce-sales-v1.0.2.sqlite` |
| `POLICY_DIR` | policy folder | `data/policies/` |
| `MAX_ITERATIONS` | loop cap | `6` |
| `SQL_TIMEOUT_SECONDS` / row cap | safety bounds | `5` / `100` |

Tests must not require a live API: the model client is injectable/mocked in
tests (lesson from `text_to_SQL`).

## 10. Testing strategy

- **Safety tests first:** every non-SELECT verb rejected *before* execution;
  multi-statement rejected; unknown table rejected; LIMIT enforced; DB file
  byte-identical after a rejected write attempt.
- **Tool tests:** schema tool returns the 6 real tables; policy search finds
  a known passage in a fixture policy file and returns its source.
- **Loop tests (mocked LLM):** DB-only question picks SQL tool; policy-only
  picks search; mixed picks both; loop stops at cap; tool error becomes an
  observation and the loop continues.
- **Scoring tests:** tool-set comparison and answer normalisation on fixtures.
- **Live check:** full 24-question evaluation run; report numbers come from
  that run's logs.

## 11. Decisions & open items (confirm before/at build)

Decided by the brief + inspirations: 3 tools; bounded loop; read-only SQL with
pre-execution rejection; JSONL step logging; 24-question tool+answer scoring;
clean-clone README; Groq + SQLGlot stack; TF-IDF policy retrieval v1.

To confirm when the provided materials are handed over:

1. **Exact policy folder** to use (path + file types, e.g. PDF vs MD/TXT).
2. **Exact format of the 24-question set** — expected-tools field name/shape
   and how answers are specified (exact string? numeric? keywords?) so the
   scorer matches the grader's intent.
3. **Revenue/status definitions** for DB answers (e.g. does "revenue" mean
   `orders.order_total` filtered by which `order_status`, or `payments.amount`
   by `payment_status`, net of `refunds`?) — pinned in `DB_SCHEMA.md`, never
   guessed by the model.
4. Groq model id preference and whether any UI beyond CLI is wanted in v1.

## 12. Build order (once approved)

1. Skeleton: config, logging, read-only connection, schema doc.
2. Safety validator + SQL tool, with safety tests.
3. Schema tool; policy ingest + retriever + policy tool.
4. Agent loop with mocked-model tests, then live wiring.
5. Evaluation runner + 24-question report.
6. README clean-clone verification (`git clone` → install → run agent → run eval).
