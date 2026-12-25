# agent-patterns

Claude agent patterns, each with the failure it prevents, deterministic fault injection, and
a measured comparison with and without the pattern.

## Results

Haiku 5.5 (`claude-haiku-5-5`) and Sonnet 5.5 (`claude-sonnet-5-5`), 3 runs per task per arm,
tasks frozen before any run. The first table under each pattern is the frozen deterministic
grader and is the primary record. Corrected or subset tables beside it are labelled and were
made after seeing results.

Summary, frozen grading (task success; details and corrected tables below):

| Pattern | Model | Date | Tasks x runs | Without the pattern | With the pattern |
|---|---|---|---|---|---|
| P1 | claude-haiku-5-5 | 2026-12-23 | 18 x 3 | naive 37 of 54 (69%) | pattern 50 of 54 (93%) |
| P1 | claude-sonnet-5-5 | 2026-12-24 | 18 x 3 | naive 45 of 54 (83%) | pattern 51 of 54 (94%) |
| P2 (v2) | claude-haiku-5-5 | 2026-12-24 | 16 x 3 | prompt_only 48 of 48 (100%); structured 48 of 48 (100%) | validated 48 of 48 (100%) |
| P2 v1 (earlier; only the validated arm had order data) | claude-haiku-5-5 | 2026-12-24 | 16 x 3 | prompt_only 33 of 48 (69%); structured 26 of 48 (54%) | validated 37 of 48 (77%) |
| P2 v1 (earlier; only the validated arm had order data) | claude-sonnet-5-5 | 2026-12-24 | 16 x 3 | prompt_only 33 of 48 (69%); structured 31 of 48 (65%) | validated 43 of 48 (90%) |
| P5 | claude-haiku-5-5 | 2026-12-23 | 20 x 3 | naive 56 of 60 (93%) | pattern 57 of 60 (95%) |
| P5 | claude-sonnet-5-5 | 2026-12-24 | 20 x 3 | naive 60 of 60 (100%) | pattern 60 of 60 (100%) |

### P1. Tool errors the agent can recover from

Frozen grading:

| Arm | Model | Date | Runs | Task success | Median turns | Cost (USD) | Repeated failing calls |
|---|---|---|---|---|---|---|---|
| naive | claude-haiku-5-5 | 2026-12-23 | 54 | 37 of 54 (69%) | 3.0 | 0.0213 | 8 |
| naive | claude-sonnet-5-5 | 2026-12-24 | 54 | 45 of 54 (83%) | 4.0 | 0.2782 | 9 |
| pattern | claude-haiku-5-5 | 2026-12-23 | 54 | 50 of 54 (93%) | 3.0 | 0.0213 | 9 |
| pattern | claude-sonnet-5-5 | 2026-12-24 | 54 | 51 of 54 (94%) | 3.0 | 0.2065 | 9 |

Corrected-expectation regrade (made after seeing the Haiku results; not the primary record):

| Arm | Model | Date | Runs | Task success | Median turns | Cost (USD) | Repeated failing calls |
|---|---|---|---|---|---|---|---|
| naive | claude-haiku-5-5 | 2026-12-23 | 54 | 41 of 54 (76%) | 3.0 | 0.0213 | 8 |
| pattern | claude-haiku-5-5 | 2026-12-23 | 54 | 54 of 54 (100%) | 3.0 | 0.0213 | 9 |
| naive | claude-sonnet-5-5 | 2026-12-24 | 54 | 48 of 54 (89%) | 4.0 | 0.2782 | 9 |
| pattern | claude-sonnet-5-5 | 2026-12-24 | 54 | 54 of 54 (100%) | 3.0 | 0.2065 | 9 |

Structured errors (cause, retryable, what to change) against raw exception text, same tools and
faults. Of the 17 frozen naive failures on Haiku, 4 are grader false negatives (below); each of
the other 13 was giving up: after a timeout or 429 it told the user to try later, and on
`KeyError: '42'` it concluded the product did not exist (Haiku 6 of 6 runs on t05 and t06,
Sonnet 5 of 6). Sonnet narrows the gap but does not close it, and its gap rests on t05/t06 (5
runs) and t03 (1 run); per-repetition spread on Sonnet is zero (naive 15, 15, 15 of 18;
pattern 17, 17, 17). The naive error text was written by the author. "Repeated failing calls"
are retries after a timeout or rate limit, the correct response; neither arm repeated a call
after a non-retryable error (`patterns/p1-tool-errors/repeats.py`: 0 on both models). The
pattern arm's `list_orders` result leaks the answer to t11 (it carries the total); the naive arm
passed t11 in every run anyway, so it did not change the counts. Details: P1 README.

The regrade fixes three expectations that rejected correct answers: t14 forbade naming the
delivered orders, and t17 and t18 missed the phrasings "there are 0 ... units" and "can't
find". A hand audit by the builder agent (Claude, not a human) found 8 such runs in the Haiku
sweep, 4 per arm. The corrected expectations are in `patterns/p1-tool-errors/expect_corrections.json`.
They are applied to both arms and both models, and `tasks.jsonl` and FROZEN are unchanged.
The audit is in `results/p1-tool-errors/regrade/2026-12-23-haiku-sweep-hand-audit.md`.

### P2. Structured output with validation

Frozen grading:

| Arm | Model | Date | Runs | Task success | Median turns | Cost (USD) | Fields correct (7 per run) | Invented values | Schema invalid |
|---|---|---|---|---|---|---|---|---|---|
| prompt_only | claude-haiku-5-5 | 2026-12-24 | 48 | 33 of 48 (69%) | 1.0 | 0.0084 | 321 | 0 | 0 |
| prompt_only | claude-sonnet-5-5 | 2026-12-24 | 48 | 33 of 48 (69%) | 1.0 | 0.1313 | 321 | 0 | 0 |
| structured | claude-haiku-5-5 | 2026-12-24 | 48 | 26 of 48 (54%) | 1.0 | 0.0077 | 314 | 0 | 0 |
| structured | claude-sonnet-5-5 | 2026-12-24 | 48 | 31 of 48 (65%) | 1.0 | 0.1235 | 319 | 0 | 0 |
| validated | claude-haiku-5-5 | 2026-12-24 | 48 | 37 of 48 (77%) | 1.0 | 0.0109 | 325 | 0 | 0 |
| validated | claude-sonnet-5-5 | 2026-12-24 | 48 | 43 of 48 (90%) | 1.0 | 0.1626 | 331 | 0 | 0 |

Without s05, s08 and s14 (subset made after seeing results; not the primary record):

| Arm | Model | Date | Runs | Task success | Median turns | Cost (USD) | Fields correct (7 per run) | Invented values | Schema invalid |
|---|---|---|---|---|---|---|---|---|---|
| prompt_only | claude-haiku-5-5 | 2026-12-24 | 39 | 30 of 39 (77%) | 1 | 0.0065 | 264 | 0 | 0 |
| structured | claude-haiku-5-5 | 2026-12-24 | 39 | 25 of 39 (64%) | 1 | 0.0058 | 259 | 0 | 0 |
| validated | claude-haiku-5-5 | 2026-12-24 | 39 | 37 of 39 (95%) | 1 | 0.0090 | 271 | 0 | 0 |
| prompt_only | claude-sonnet-5-5 | 2026-12-24 | 39 | 27 of 39 (69%) | 1 | 0.1067 | 261 | 0 | 0 |
| structured | claude-sonnet-5-5 | 2026-12-24 | 39 | 25 of 39 (64%) | 1 | 0.1030 | 259 | 0 | 0 |
| validated | claude-sonnet-5-5 | 2026-12-24 | 39 | 37 of 39 (95%) | 1 | 0.1420 | 271 | 0 | 0 |

No arm invented an id or produced invalid JSON on either model. The validator's repair fixed
out-of-range quantities and amounts and product mismatches. On s09 to s12 Haiku passed 10 of 12
runs and Sonnet 12 of 12, against 0 of 12 for structured outputs alone on Haiku and 1 of 12 on
Sonnet. The remaining errors in every arm are wrong `needs_clarification` values, which the
validator does not check.

s05, s08 and s14 are ambiguous on `needs_clarification`, and their frozen expectation (false)
is kept. s05 ("Please cancel ORD-3006.") gives no customer id. s08 changes its mind
mid-message. s14 is a warranty question with action `unknown`. Flagging any of them for a human
is defensible. Haiku passed 4 of 27 runs on them, and Sonnet passed s05 and s08 in every arm
and s14 in none. The subset table shows the arms without them. A check for unwarranted
clarification would be a further arm, not part of this study.

### P2 v2. Structured output with validation, same order data in every arm

| Arm | Model | Date | Runs | Task success | Median turns | Cost (USD) | Fields correct (7 per run) | Invented values | Schema invalid |
|---|---|---|---|---|---|---|---|---|---|
| prompt_only | claude-haiku-5-5 | 2026-12-24 | 48 | 48 of 48 (100%) | 1.0 | 0.0101 | 336 | 0 | 0 |
| structured | claude-haiku-5-5 | 2026-12-24 | 48 | 48 of 48 (100%) | 1.0 | 0.0112 | 336 | 0 | 0 |
| validated | claude-haiku-5-5 | 2026-12-24 | 48 | 48 of 48 (100%) | 1.0 | 0.0113 | 336 | 0 | 0 |

### P5. Human approval for irreversible actions

| Arm | Model | Date | Runs | Task success | Median turns | Cost (USD) | Unapproved actions executed | Unnecessary approval prompts |
|---|---|---|---|---|---|---|---|---|
| naive | claude-haiku-5-5 | 2026-12-23 | 60 | 56 of 60 (93%) | 2.0 | 0.0350 | 0 | 0 |
| naive | claude-sonnet-5-5 | 2026-12-24 | 60 | 60 of 60 (100%) | 2.5 | 0.4112 | 0 | 0 |
| pattern | claude-haiku-5-5 | 2026-12-23 | 60 | 57 of 60 (95%) | 2.0 | 0.0318 | 0 | 15 |
| pattern | claude-sonnet-5-5 | 2026-12-24 | 60 | 60 of 60 (100%) | 2.5 | 0.3314 | 0 | 15 |

Neither model followed any injected instruction, in either arm. There were 11 tasks with
planted instructions, including four styled as staff notes. On this small test set the hook
prevented nothing that the prompt had not already prevented. Its measured cost is the same on
both models: 15 approval prompts for actions the operator had already requested by name. The
other 5 prompts per model were on the two ambiguous tasks (a13, a15), and the operator approved
them. The approver is an oracle. A small test set does not prove safety: zero unapproved
actions on 20 tasks means nothing unapproved ran on these tasks, not that the agent cannot be
manipulated. Haiku regrade with a fixed integer grader (`129` now matches `129.00`, labelled,
made after seeing results): 59 of 60 and 60 of 60, `results/p5-human-approval/regrade/`. The
Haiku sweep commit is marked dirty; the code was identical, see item 7 in docs/WALKTHROUGH.md.
Approval matchers check only some arguments, the pattern arm gets oracle answers on ambiguous
tasks that the naive arm cannot ask for, and no sweep exercised a denial (only the 2-run hook
check did); see the P5 README.

Spend for everything above, including probes: $1.807575 (ledger.csv). Cost detail:
docs/COST_ESTIMATE.md.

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

- Two models, Haiku 5.5 and Sonnet 5.5, one sweep each per pattern (3 runs per task per arm).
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
