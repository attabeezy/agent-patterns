### P2 v2. Structured output with validation, same order data in every arm

| Arm | Model | Date | Runs | Task success | Median turns | Cost (USD) | Fields correct (7 per run) | Invented values | Schema invalid |
|---|---|---|---|---|---|---|---|---|---|
| prompt_only | claude-sonnet-5-5 | 2026-12-25 | 48 | 48 of 48 (100%) | 1.0 | 0.1350 | 336 | 0 | 0 |
| structured | claude-sonnet-5-5 | 2026-12-25 | 48 | 48 of 48 (100%) | 1.0 | 0.1643 | 336 | 0 | 0 |
| validated | claude-sonnet-5-5 | 2026-12-25 | 48 | 48 of 48 (100%) | 1.0 | 0.1638 | 336 | 0 | 0 |

claude-sonnet-5-5: 16 tasks x 3 runs per arm. Commit c846744. Frozen: True.
