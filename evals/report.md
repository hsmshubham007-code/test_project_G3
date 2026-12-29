# Evaluation report — support assistant (24 questions)

- **Correct tool: 19 / 24**
- **Correct answer: 15 / 24**

## By category

| Category | Questions | Correct tool | Correct answer |
|---|---:|---:|---:|
| both | 6 | 5 | 3 |
| database | 7 | 7 | 4 |
| document | 7 | 7 | 7 |
| neither | 4 | 0 | 1 |

## Failure taxonomy

- error: 2
- right-tool-wrong-answer: 6
- wrong-tool: 5

## Per question

| ID | Category | Expected tools | Tools used | Tool? | Answer? | Steps | Stop |
|---|---|---|---|---|---|---:|---|
| Q01 | database | run_sql_readonly | run_sql_readonly | yes | no | 2 | answered |
| Q02 | database | run_sql_readonly | run_sql_readonly | yes | yes | 3 | answered |
| Q03 | database | run_sql_readonly | run_sql_readonly | yes | yes | 2 | answered |
| Q04 | database | run_sql_readonly | run_sql_readonly | yes | yes | 2 | answered |
| Q05 | database | run_sql_readonly | run_sql_readonly | yes | no | 3 | answered |
| Q06 | database | run_sql_readonly | run_sql_readonly | yes | no | 2 | answered |
| Q07 | database | run_sql_readonly | run_sql_readonly | yes | yes | 2 | answered |
| Q08 | document | search_policies | search_policies | yes | yes | 2 | answered |
| Q09 | document | search_policies | search_policies | yes | yes | 2 | answered |
| Q10 | document | search_policies | search_policies | yes | yes | 2 | answered |
| Q11 | document | search_policies | search_policies | yes | yes | 2 | answered |
| Q12 | document | search_policies | search_policies | yes | yes | 2 | answered |
| Q13 | document | search_policies | search_policies | yes | yes | 2 | answered |
| Q14 | document | search_policies | search_policies | yes | yes | 3 | answered |
| Q15 | both | run_sql_readonly, search_policies | search_policies | no | yes | 2 | answered |
| Q16 | both | run_sql_readonly, search_policies | search_policies, run_sql_readonly | yes | no | 2 | answered |
| Q17 | both | run_sql_readonly, search_policies | search_policies, run_sql_readonly | yes | yes | 2 | answered |
| Q18 | both | run_sql_readonly, search_policies | search_policies, run_sql_readonly | yes | no | 2 | answered |
| Q19 | both | run_sql_readonly, search_policies | run_sql_readonly, search_policies | yes | yes | 2 | answered |
| Q20 | both | run_sql_readonly, search_policies | search_policies, run_sql_readonly | yes | no | 2 | error |
| Q21 | neither | (none) | search_policies | no | no | 4 | answered |
| Q22 | neither | (none) | inspect_schema | no | no | 3 | error |
| Q23 | neither | (none) | search_policies | no | no | 3 | answered |
| Q24 | neither | (none) | inspect_schema | no | yes | 2 | answered |

Full expected/got answers and log paths are in `results.json`.
