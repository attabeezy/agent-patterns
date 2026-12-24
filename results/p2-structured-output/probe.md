### P2. Structured output with validation

| Arm | Model | Date | Runs | Task success | Median turns | Cost (USD) | Fields correct (7 per run) | Invented values | Schema invalid |
|---|---|---|---|---|---|---|---|---|---|
| prompt_only | claude-haiku-5-5 | 2026-12-24 | 5 | 5 of 5 (100%) | 1 | 0.0007 | 35 | 0 | 0 |
| structured | claude-haiku-5-5 | 2026-12-24 | 5 | 4 of 5 (80%) | 1 | 0.0007 | 34 | 0 | 0 |
| validated | claude-haiku-5-5 | 2026-12-24 | 5 | 5 of 5 (100%) | 1 | 0.0009 | 35 | 0 | 0 |

5 tasks x 1 runs per arm. Commit 06bce81. Frozen: False. PROBE, not a headline result.
