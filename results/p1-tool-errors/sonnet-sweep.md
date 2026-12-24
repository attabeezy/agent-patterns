### P1. Tool errors the agent can recover from

| Arm | Model | Date | Runs | Task success | Median turns | Cost (USD) | Repeated failing calls |
|---|---|---|---|---|---|---|---|
| naive | claude-sonnet-5-5 | 2026-12-24 | 54 | 45 of 54 (83%) | 4.0 | 0.2782 | 9 |
| pattern | claude-sonnet-5-5 | 2026-12-24 | 54 | 51 of 54 (94%) | 3.0 | 0.2065 | 9 |

claude-sonnet-5-5: 18 tasks x 3 runs per arm. Commit 72197ce. Frozen: True.
