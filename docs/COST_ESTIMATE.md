# Cost estimate for the first live runs

Produced offline by `uv run patterns estimate` (src/agent_patterns/estimate.py) on
2026-12-23. No API call was made. These are estimates, not measurements.

Method:

- Tokens are characters / 4, not tokenizer counts.
- Input per run: system prompt + tool schemas (JSON) + task prompt, plus an assumed 2,000
  tokens of Agent SDK CLI overhead, re-read on every model turn, plus a growing history of tool
  results (mean size of each arm's real formatted tool outputs) and model output.
- Model turns per task: the ideal recovery path (one turn per needed tool call plus the
  answer). Real runs, especially naive arms, will take more.
- Output: an assumed 300 tokens per turn, covering text, tool calls and adaptive thinking.
- No prompt caching assumed, which overstates input cost if the CLI caches the prefix.
- Prices: Haiku 5.5 $0.10 / $0.50 per MTok, Sonnet 5.5 $2 / $10 per MTok (DECISIONS.md).

## First 5 runs per arm

| Pattern | Arm | Input tokens/run | Output tokens/run | Haiku 5.5, 5 runs | Sonnet 5.5, 5 runs |
|---|---|---|---|---|---|
| P1 | naive | 9,877 | 1,100 | $0.0077 | $0.1538 |
| P1 | pattern | 10,006 | 1,100 | $0.0078 | $0.1551 |
| P5 | naive | 7,994 | 844 | $0.0061 | $0.1221 |
| P5 | pattern | 7,994 | 844 | $0.0061 | $0.1221 |
| | total | | | $0.0277 | $0.5530 |

## Full sweeps (extrapolated, 3 runs x all tasks x 2 arms)

| Pattern | Runs | Haiku 5.5 | Sonnet 5.5 |
|---|---|---|---|
| P1 | 108 | about $0.17 | about $3.33 |
| P5 | 96 | about $0.12 | about $2.34 |

The per-run ceiling is `max_budget_usd=0.05` (a client-side estimate in the SDK) and
`max_turns=12`. If the first 5 Haiku runs cost more than 3x the estimate, recalculate before
continuing. A Sonnet sweep of either pattern is above the $2 ask threshold and needs approval;
the eval refuses it without `--allow-over-2`.
