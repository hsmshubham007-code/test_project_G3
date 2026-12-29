# Evaluation report — support assistant (24 questions)

- **Correct tool: 11 / 24**
- **Correct answer: 7 / 24**

## By category

| Category | Questions | Correct tool | Correct answer |
|---|---:|---:|---:|
| both | 6 | 0 | 0 |
| database | 7 | 7 | 6 |
| document | 7 | 0 | 0 |
| neither | 4 | 4 | 1 |

## Failure taxonomy

- error: 16
- right-tool-wrong-answer: 4
- wrong-tool: 13

Largest failure category: **error** (16)

## Per question

| ID | Category | Expected tools | Tools used | Tool? | Answer? | Steps | Stop |
|---|---|---|---|---|---|---:|---|
| Q01 | database | run_sql_readonly | inspect_schema, run_sql_readonly | yes | yes | 3 | answered |
| Q02 | database | run_sql_readonly | inspect_schema, run_sql_readonly | yes | yes | 4 | answered |
| Q03 | database | run_sql_readonly | inspect_schema, run_sql_readonly | yes | yes | 3 | answered |
| Q04 | database | run_sql_readonly | inspect_schema, run_sql_readonly | yes | yes | 3 | answered |
| Q05 | database | run_sql_readonly | run_sql_readonly | yes | no | 3 | answered |
| Q06 | database | run_sql_readonly | run_sql_readonly | yes | yes | 2 | answered |
| Q07 | database | run_sql_readonly | inspect_schema, run_sql_readonly | yes | yes | 3 | answered |
| Q08 | document | search_policies | (none) | no | no | 1 | error |
| Q09 | document | search_policies | (none) | no | no | 1 | error |
| Q10 | document | search_policies | (none) | no | no | 1 | error |
| Q11 | document | search_policies | (none) | no | no | 1 | error |
| Q12 | document | search_policies | (none) | no | no | 1 | error |
| Q13 | document | search_policies | (none) | no | no | 1 | error |
| Q14 | document | search_policies | (none) | no | no | 1 | error |
| Q15 | both | run_sql_readonly, search_policies | (none) | no | no | 1 | error |
| Q16 | both | run_sql_readonly, search_policies | (none) | no | no | 1 | error |
| Q17 | both | run_sql_readonly, search_policies | (none) | no | no | 1 | error |
| Q18 | both | run_sql_readonly, search_policies | (none) | no | no | 1 | error |
| Q19 | both | run_sql_readonly, search_policies | (none) | no | no | 1 | error |
| Q20 | both | run_sql_readonly, search_policies | (none) | no | no | 1 | error |
| Q21 | neither | (none) | (none) | yes | no | 1 | error |
| Q22 | neither | (none) | (none) | yes | yes | 1 | answered |
| Q23 | neither | (none) | (none) | yes | no | 1 | error |
| Q24 | neither | (none) | (none) | yes | no | 1 | error |

Full expected/got answers and log paths are in `results.json`.
