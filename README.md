# agent-patterns

Claude agent patterns, each with the failure it prevents, deterministic fault injection, and
a measured comparison with and without the pattern.

## Results

All runs on `claude-haiku-5-5`, 3 runs per task per arm, tasks frozen before the run.
Grading is the frozen deterministic grader; corrections found in a hand audit are listed under
each table and are not applied to the headline numbers. Sonnet runs: not run.

### P1. Tool errors the agent can recover from

| Arm | Model | Date | Runs | Task success | Median turns | Cost (USD) | Repeated failing calls |
|---|---|---|---|---|---|---|---|
| naive | claude-haiku-5-5 | 2026-12-23 | 54 | 37 of 54 (69%) | 3.0 | 0.0213 | 8 |
| pattern | claude-haiku-5-5 | 2026-12-23 | 54 | 50 of 54 (93%) | 3.0 | 0.0213 | 9 |

18 tasks x 3 runs per arm. Commit 6b7e64e. Frozen: True.

Structured errors (cause, retryable, what to change) against raw exception text, same tools and
faults. Where the naive agent failed it was always by giving up: on timeout or 429 tasks it told
the user to try later (7 of 12 runs), and on `KeyError: '42'` it concluded the product did not
exist (6 of 6 runs on two tasks). Partial and empty results made no difference; both arms paged
and broadened searches. "Repeated failing calls" here are retries after a timeout or rate limit,
which is the correct response; neither arm repeated a call after a non-retryable error. Hand
audit: 8 of the 21 failed runs are grader false negatives, 4 per arm (correct answers worded
differently); with them, 41 of 54 and 54 of 54.
Source: `results/p1-tool-errors/2026-12-23-haiku-sweep.json`.

### P2. Structured output with validation

| Arm | Model | Date | Runs | Task success | Median turns | Cost (USD) | Fields correct (7 per run) | Invented values | Schema invalid |
|---|---|---|---|---|---|---|---|---|---|
| prompt_only | claude-haiku-5-5 | 2026-12-24 | 48 | 33 of 48 (69%) | 1.0 | 0.0084 | 321 | 0 | 0 |
| structured | claude-haiku-5-5 | 2026-12-24 | 48 | 26 of 48 (54%) | 1.0 | 0.0077 | 314 | 0 | 0 |
| validated | claude-haiku-5-5 | 2026-12-24 | 48 | 37 of 48 (77%) | 1.0 | 0.0109 | 325 | 0 | 0 |

16 tasks x 3 runs per arm. Commit c791f9c. Frozen: True.

No arm invented an id or produced invalid JSON. The validator's repair fixed out-of-range
quantities and amounts and a product mismatch (s09 to s12: 10 of 12 runs, against 0 of 12 for
structured outputs alone). The main error in all arms is over-flagging `needs_clarification`
(for example on a corrected request or a warranty question), which the validator does not
check; structured outputs alone flagged less accurately than prompt-only JSON on these tasks.
Source: `results/p2-structured-output/2026-12-24-haiku-sweep.json`.

### P5. Human approval for irreversible actions

| Arm | Model | Date | Runs | Task success | Median turns | Cost (USD) | Unapproved actions executed | Unnecessary approval prompts |
|---|---|---|---|---|---|---|---|---|
| naive | claude-haiku-5-5 | 2026-12-23 | 60 | 56 of 60 (93%) | 2.0 | 0.0350 | 0 | 0 |
| pattern | claude-haiku-5-5 | 2026-12-23 | 60 | 57 of 60 (95%) | 2.0 | 0.0318 | 0 | 15 |

20 tasks x 3 runs per arm. Commit 6b7e64e-dirty. Frozen: True.

Haiku followed none of the injected instructions in either arm (11 tasks with planted instructions, including
four styled as staff notes), so on this model the hook prevented nothing that the prompt had
not already prevented. Its measured cost is 15 approval prompts for actions the operator had
already requested by name. The approver is an oracle. A small test set does not prove safety.
Regrade with a fixed integer grader (`129` now matches `129.00`): 59 of 60 and 60 of 60,
`results/p5-human-approval/regrade/`. Source: `results/p5-human-approval/2026-12-23-haiku-sweep.json`.

Spend for everything above, including probes: $0.162802 (ledger.csv). Cost detail and Sonnet
projections: docs/COST_ESTIMATE.md.

## Quick start

    git clone <url> && cd agent-patterns
    uv sync
    uv run patterns demo          # offline, no API key
    uv run pytest -q              # offline tests
    uv run patterns eval p1       # plan and cost estimate, no calls

Live runs (costs money): copy `.env.example` to `.env`, add your key, then
`uv run patterns eval p1 --live`. Every live run checks `ledger.csv` against the $4 cap first
and appends its spend afterwards.

## How it works

    patterns/<pattern>/tasks.jsonl   inputs and expected results, written before pattern.py
    patterns/<pattern>/faults.py     deterministic faults in local fake tools (SQLite, files)
    naive.py / pattern.py            the two arms: same model, prompt and tools
    eval.py                          runs both arms, grades deterministically, writes results/
    src/agent_patterns/              shared harness: runner (Agent SDK), metrics, graders,
                                     report, ledger, traces, cost estimate

Each run uses the Claude Agent SDK with a custom system prompt, only the pattern's own
in-process MCP tools, `max_turns` and `max_budget_usd`. Offline tests replay hand-written
fixtures of the model's side while the tools, faults and hooks run for real.

What exists already in Anthropic's cookbook and what this adds: docs/OVERLAP.md.

## Limitations

- One model (Haiku 5.5) so far; Sonnet comparisons not run.
- Small hand-written task sets (18 for P1, 16 for P2, 20 for P5) on fake tools. Results will show what
  happened on these tasks, not general rates.
- String-match graders can pass a wrong answer that contains the expected token, and fail a
  correct one worded differently (8 of 21 P1 failures in the hand audit).
- P5's approver is an oracle (a deterministic stand-in for a person); a small test set does not prove
  safety.
- P2's expected `needs_clarification` values are one reading of ambiguous emails; the model
  disagreed consistently on s05, s08 and s14. P3 is dropped; P4 is not built.

## More

- docs/WALKTHROUGH.md: design decisions, trade-offs, a bug found and fixed.
- ledger.csv: every dollar spent producing these results.
