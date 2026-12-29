# Evaluation report — support assistant (24 questions)

- **Correct tool: 19 / 24**
- **Correct answer: 12 / 24**

## By category

| Category | Questions | Correct tool | Correct answer |
|---|---:|---:|---:|
| both | 6 | 1 | 2 |
| database | 7 | 7 | 5 |
| document | 7 | 7 | 5 |
| neither | 4 | 4 | 0 |

## Failure taxonomy

- error: 12
- right-tool-wrong-answer: 8
- wrong-tool: 5

Largest failure category: **error** (12)

## Per question

| ID | Category | Expected tools | Tools used | Tool? | Answer? | Steps | Stop |
|---|---|---|---|---|---|---:|---|
| Q01 | database | run_sql_readonly | run_sql_readonly | yes | yes | 2 | answered |
| Q02 | database | run_sql_readonly | run_sql_readonly | yes | yes | 3 | answered |
| Q03 | database | run_sql_readonly | run_sql_readonly | yes | no | 2 | error |
| Q04 | database | run_sql_readonly | run_sql_readonly | yes | yes | 2 | answered |
| Q05 | database | run_sql_readonly | run_sql_readonly | yes | no | 3 | error |
| Q06 | database | run_sql_readonly | run_sql_readonly | yes | yes | 2 | answered |
| Q07 | database | run_sql_readonly | run_sql_readonly | yes | yes | 2 | answered |
| Q08 | document | search_policies | search_policies | yes | yes | 2 | answered |
| Q09 | document | search_policies | search_policies | yes | yes | 2 | answered |
| Q10 | document | search_policies | search_policies | yes | yes | 2 | answered |
| Q11 | document | search_policies | search_policies | yes | yes | 2 | answered |
| Q12 | document | search_policies | search_policies | yes | yes | 2 | answered |
| Q13 | document | search_policies | search_policies | yes | no | 2 | error |
| Q14 | document | search_policies | search_policies | yes | no | 3 | error |
| Q15 | both | run_sql_readonly, search_policies | search_policies | no | yes | 2 | answered |
| Q16 | both | run_sql_readonly, search_policies | run_sql_readonly, search_policies | yes | yes | 2 | answered |
| Q17 | both | run_sql_readonly, search_policies | (none) | no | no | 1 | error |
| Q18 | both | run_sql_readonly, search_policies | (none) | no | no | 1 | error |
| Q19 | both | run_sql_readonly, search_policies | (none) | no | no | 1 | error |
| Q20 | both | run_sql_readonly, search_policies | (none) | no | no | 1 | error |
| Q21 | neither | (none) | (none) | yes | no | 1 | error |
| Q22 | neither | (none) | (none) | yes | no | 1 | error |
| Q23 | neither | (none) | (none) | yes | no | 1 | error |
| Q24 | neither | (none) | (none) | yes | no | 1 | error |

Full expected/got answers and log paths are in `results.json`.
