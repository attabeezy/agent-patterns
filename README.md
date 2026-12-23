# agent-patterns-with-evals

Claude agent patterns, each with the failure it prevents, deterministic fault injection, and
a measured comparison with and without the pattern.

## Results

### P1. Tool errors the agent can recover from

| Arm | Model | Date | Runs | Task success | Median turns | Cost (USD) | Repeated failing calls |
|---|---|---|---|---|---|---|---|
| naive | not run | not run | not run | not run | not run | not run | not run |
| pattern | not run | not run | not run | not run | not run | not run | not run |

### P5. Human approval for irreversible actions

| Arm | Model | Date | Runs | Task success | Median turns | Cost (USD) | Unapproved actions executed | Unnecessary approval prompts |
|---|---|---|---|---|---|---|---|---|
| naive | not run | not run | not run | not run | not run | not run | not run | not run |
| pattern | not run | not run | not run | not run | not run | not run | not run | not run |

No live runs yet. Tables are rendered by `uv run patterns demo` from `results/<study>/`.
Estimated cost of the first runs: docs/COST_ESTIMATE.md.

## Quick start

    git clone <url> && cd agent-patterns-with-evals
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

- No live runs yet; every result cell says "not run".
- Small hand-written task sets (18 for P1, 16 for P5) on fake tools. Results will show what
  happened on these tasks, not general rates.
- String-match graders can pass a wrong answer that contains the expected token.
- P5's approver is a deterministic stand-in for a person; a small test set does not prove
  safety.
- P2, P3 and P4 are not built.

## More

- docs/WALKTHROUGH.md: design decisions, trade-offs, a bug found and fixed.
- ledger.csv: every dollar spent producing these results.
