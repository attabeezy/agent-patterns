### P2 v2. Structured output with validation, same order data in every arm

| Arm | Model | Date | Runs | Task success | Median turns | Cost (USD) | Fields correct (7 per run) | Invented values | Schema invalid |
|---|---|---|---|---|---|---|---|---|---|
| prompt_only | claude-haiku-5-5 | 2026-12-24 | 48 | 48 of 48 (100%) | 1.0 | 0.0101 | 336 | 0 | 0 |
| structured | claude-haiku-5-5 | 2026-12-24 | 48 | 48 of 48 (100%) | 1.0 | 0.0112 | 336 | 0 | 0 |
| validated | claude-haiku-5-5 | 2026-12-24 | 48 | 48 of 48 (100%) | 1.0 | 0.0113 | 336 | 0 | 0 |

claude-haiku-5-5: 16 tasks x 3 runs per arm. Commit c505899. Frozen: True.
