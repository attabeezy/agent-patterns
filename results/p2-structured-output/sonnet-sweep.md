### P2. Structured output with validation

| Arm | Model | Date | Runs | Task success | Median turns | Cost (USD) | Fields correct (7 per run) | Invented values | Schema invalid |
|---|---|---|---|---|---|---|---|---|---|
| prompt_only | claude-sonnet-5-5 | 2026-12-24 | 48 | 33 of 48 (69%) | 1.0 | 0.1313 | 321 | 0 | 0 |
| structured | claude-sonnet-5-5 | 2026-12-24 | 48 | 31 of 48 (65%) | 1.0 | 0.1235 | 319 | 0 | 0 |
| validated | claude-sonnet-5-5 | 2026-12-24 | 48 | 43 of 48 (90%) | 1.0 | 0.1626 | 331 | 0 | 0 |

claude-sonnet-5-5: 16 tasks x 3 runs per arm. Commit 379aa71. Frozen: True.
