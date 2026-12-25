# Cost of live runs

## Measured Haiku 5.5 sweeps (2026-12-23 and 2026-12-24)

From ledger.csv (Agent SDK runs: `total_cost_usd`; P2: API usage x price table).

| Pattern | Runs | Input | Output | Cache read | Cache write | Cost | Per run |
|---|---|---|---|---|---|---|---|
| P1 | 108 | 132,166 | 32,282 | 493,822 | 65,749 | $0.042514 | $0.00039 |
| P5 | 120 | 147,156 | 66,243 | 604,022 | 103,024 | $0.066755 | $0.00056 |
| P2 | 144 runs (156 calls) | 86,271 | 36,720 | 0 | 0 | $0.026987 | $0.00019 |

Total spend before the Sonnet sweeps, including probes and the hook check: $0.162802.

## Measured Sonnet 5.5 sweeps (2026-12-24)

Released with a combined hard stop of $1.80 and an abort if the first 5 runs of either sweep
projected the sweep above its limit (P1 limit $1.20, P2 limit $1.31 = $1.80 minus P1 spend).

| Pattern | Runs | Input | Output | Cache read | Cache write | Cost | Per run | Projection after 5 runs |
|---|---|---|---|---|---|---|---|---|
| P1 | 108 | 132,180 | 26,851 | 469,766 | 71,847 | $0.484677 | $0.0045 | $0.50 |
| P2 | 144 runs (156 calls) | 86,244 | 24,495 | 0 | 0 | $0.417438 | $0.0029 | $0.36 |
| P5 | 120 | 147,140 | 50,207 | 575,966 | 81,944 | $0.742658 | $0.0062 | $0.62 |

Both together: $0.902115, below the $1.80 stop and the earlier same-token projection ($1.39).
P5 was released separately with a $1.60 hard stop and cost $0.742658, against a same-token
projection of $1.34 and a character estimate of $2.94.
P1 needed `--allow-over-2` because its character-based estimate ($3.3 for the sweep) is about
4x the measured cost; the hard stop and the 5-run check stayed below $2.

## P2 v2 sweeps (2026-12-24 and 2026-12-25)

Released after the review with a hard stop of $0.90 for both models and the 5-run projection
abort (Haiku limit $0.10, Sonnet $0.86).

| Model | Runs | Input | Output | Cost | Projection after 5 runs |
|---|---|---|---|---|---|
| Haiku 5.5 | 144 | 150,039 | 35,249 | $0.032628 | $0.04 |
| Sonnet 5.5 | 144 | 150,039 | 16,298 | $0.463058 | $0.40 |

Both: $0.495686.

Total project spend: $2.303261 of the $4 cap (ledger.csv).

## Guards that were too conservative for Sonnet P5

The character estimate for the Sonnet P5 sweep is $2.94, against $1.34 from measured Haiku
tokens at Sonnet prices (the same method overstated P1 and P2 by 1.3x to 1.8x, the character
estimate by about 4x). Two guards used that estimate:

- The $2 ask threshold. Overridden with `--allow-over-2` with lead approval, on the measured
  projection and the $1.60 hard stop, both under $2.
- The $4 project cap (`ledger.check_cap`). It refused $1.06 spent + $2.94 estimated. Fixed, with
  lead approval, by using min(estimate, hard stop) as the plan when `--max-spend` is set.
  SpendGuard already refuses the next run once spend plus twice the costliest run could cross
  the hard stop, so a sweep cannot spend more than its hard stop. The cap itself is unchanged:
  without `--max-spend` the estimate is still the plan, and a hard stop that would cross $4 is
  still refused (`tests/test_harness.py::test_check_cap_uses_hard_stop_when_set`).

## Sonnet 5.5 projection (same tokens, Sonnet prices: $2 / $10, cache read $0.10, write $2.50)

| Pattern | Runs | Projected cost |
|---|---|---|
| P1 | 108 | $0.80 |
| P5 | 120 | $1.27 |
| P2 | 144 | $0.54 |
| All three | 372 | $2.61 |

Correction (2026-12-25): this projection first used $0.20 per MTok for Sonnet 5.5 cache reads
($0.85 for P1, $1.34 for P5, $2.73 in all). Sonnet 5.5 cache reads cost $0.10 (0.05x input);
the per-model `costUSD` in every live trace matches $0.10, and Haiku 5.5 cache reads $0.01
(0.1x). `prices.py` now has a per-model cache-read price. Recorded costs come from the CLI's
`total_cost_usd` (P1, P5) or from API usage with no cache tokens (P2), so no recorded cost
changes. Some figures below quote the old projection ($1.34 for P5) as it was used at the time.

Token columns for Agent SDK runs sum `model_usage` over all models. Each CLI run also makes a
small `claude-haiku-5-5` side call (about 1,200 input tokens), so the Sonnet rows' token counts
include those Haiku tokens. Costs are unaffected: they are the CLI's own totals.

This assumes Sonnet uses as many tokens as Haiku; Sonnet may think more, so treat these as a
lower bound and keep `--max-spend` set. Remaining budget after the Haiku sweeps: about $3.84.

Proposal made before the Sonnet runs (P1 and P2 were then released, see above):

1. P1 and P2 on Sonnet (about $1.39): both showed a gap on Haiku, and the question is whether
   a stronger model closes it.
2. P5 on Sonnet (about $1.34) only if budget remains: Haiku followed no injection, so the
   expected Sonnet result is the same approval cost with no prevented action.

Running all three would be about $2.73 with a hard stop at $3.20, which is above the $2
single-sweep ask threshold in total, so it needs approval.

## Measured probes (Haiku 5.5, 2026-12-23)

Source: `results/p1-tool-errors/2026-12-23-probe.json` and
`results/p5-human-approval/2026-12-23-probe.json` (probes, not headline results), ledger rows
`p1-tool-errors-probe-776f17` and `p5-human-approval-probe-ef9fac`. 5 tasks x 1 run x 2 arms
each. Tokens come from `ResultMessage.model_usage`; the price table reproduces
`total_cost_usd` exactly for these runs.

| Pattern | Runs | Input | Output | Cache read | Cache write | Cost | Cost per run |
|---|---|---|---|---|---|---|---|
| P1 | 10 | 12,198 | 2,577 | 36,890 | 8,104 | $0.003890 | $0.00039 |
| P5 | 10 | 12,264 | 7,881 | 63,329 | 14,641 | $0.007630 | $0.00076 |

The CLI caches the prompt prefix (5-minute cache writes, then reads), so most input is
billed at the cache-read rate. The offline estimate below overstated cost about 4x (P1) and
1.6x (P5): it assumed no caching and 2,000 tokens of CLI overhead, but under-counted P5 turns
(a01 took 11 turns because P5 has no get-order-by-id tool, so the model scans every
customer).

## Proposed sweeps (3 runs x all tasks x 2 arms), scaled from the probe means

| Pattern | Runs | Haiku 5.5 | Sonnet 5.5 (same token mix, Sonnet prices) |
|---|---|---|---|
| P1 | 108 | $0.042 | $0.84 |
| P5 | 96 | $0.073 | $1.47 |
| Both | 204 | $0.115 | $2.31 |

The Sonnet column assumes Sonnet uses the same tokens as Haiku; it may think more. Each
Sonnet sweep is below the $2 ask threshold on its own, the two together are above it.
Spend so far (all five ledger rows, including two superseded probes and the hook check):
$0.024222.

## Earlier estimate (offline, before any live run; kept for comparison)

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
- Prices: Haiku 5.5 $0.10 / $0.50 per MTok, Sonnet 5.5 $2 / $10 per MTok (DECISIONS.md); cache
  reads Haiku $0.01, Sonnet $0.10.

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
