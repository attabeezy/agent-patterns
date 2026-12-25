# P1. Tool errors the agent can recover from

**Problem.** When a tool fails, most code hands the model the raw exception text:
`Error: KeyError: '42'` or `Error: TimeoutError: timed out`. The model cannot tell a bad input
from a missing record from a transient outage, so it retries calls that cannot succeed, or gives
up on calls that would succeed on retry. Empty and partial results have the same problem: an
empty list or a `next_cursor` field says nothing about what to do next.

**Pattern.** Every tool failure carries the cause, whether retrying can help, and what to
change. Empty and partial results say so explicitly.

## Results

| Arm | Model | Date | Runs | Task success | Median turns | Cost (USD) | Repeated failing calls |
|---|---|---|---|---|---|---|---|
| naive | claude-haiku-5-5 | 2026-12-23 | 54 | 37 of 54 (69%) | 3.0 | 0.0213 | 8 |
| naive | claude-sonnet-5-5 | 2026-12-24 | 54 | 45 of 54 (83%) | 4.0 | 0.2782 | 9 |
| pattern | claude-haiku-5-5 | 2026-12-23 | 54 | 50 of 54 (93%) | 3.0 | 0.0213 | 9 |
| pattern | claude-sonnet-5-5 | 2026-12-24 | 54 | 51 of 54 (94%) | 3.0 | 0.2065 | 9 |

Frozen grading, the primary record. A corrected-expectation regrade (t14, t17, t18; made after seeing the Haiku results, applied to both arms) gives Haiku 41 and 54 of 54, Sonnet 48 and 54 of 54. See the main README and `results/p1-tool-errors/regrade/`.
Source: `results/p1-tool-errors/2026-12-23-haiku-sweep.json` and `2026-12-24-sonnet-sweep.json`, rendered by `uv run patterns demo`.

## How it works

    task (tasks.jsonl) -> Agent SDK run (same model, prompt, tools in both arms)
        tool call -> tools.py (fake SQLite shop) -> faults.py (scheduled fault?)
            naive.py   formats: "Error: <raw exception>"  | raw JSON payload
            pattern.py formats: {cause, retryable, what_to_change} | {partial, empty, ...}
    final answer -> graders.check_text (deterministic) ; tool calls -> repeated failing calls

Core of the pattern (`pattern.py`):

```python
def format_fault(fault):
    return text_result(
        {
            "ok": False,
            "error": fault.kind,  # timeout, rate_limit, malformed_input, not_found
            "cause": fault.cause,  # "sku '42' is not in the expected format"
            "retryable": fault.retryable,  # False for not_found
            "what_to_change": fault.what_to_change,
            **fault.details,  # field, got, expected, retry_after_seconds
        },
        is_error=True,
    )
```

Faults (all deterministic, scheduled by call number in each task):

| Fault | How it is triggered | Naive sees | Pattern sees |
|---|---|---|---|
| timeout | injected on calls N | `Error: TimeoutError: timed out` | cause, retryable, retry same call |
| rate limit | injected on calls N | `Error: HTTPError: 429 ...` | cause, retryable, retry_after |
| malformed input | user writes `item 42`, tool wants `SKU-0042` | `Error: KeyError: '42'` | field, got, expected format |
| not found | record does not exist | `Error: KeyError: 'SKU-0999'` | retryable false, tell the user |
| empty result | literal query matches nothing, or index rebuilding | `[]` | empty, cause, what to try |
| partial result | 5 orders per page | `{"items": [...], "next_cursor": "p2"}` | partial, total, how to get the rest |

18 tasks cover the six kinds, some combined. Expected answers were written and checked against
the store (`tests/test_p1_tasks.py`) before `pattern.py` existed (see git history).

## Run it

    uv run patterns eval p1             # plan and cost estimate, no calls
    uv run patterns eval p1 --live      # costs money; checks ledger.csv against the $4 cap

## When to use it

Any tool that can fail in more than one way, and any list or search tool that can return
nothing or a page. The structured form costs a few dozen tokens per error.

## When not to

If a tool never fails in a way the model can act on (for example, an internal invariant), a
plain error is enough. Structured errors also do not replace input validation in the tool.

## Limitations

- Fake tools and small, hand-written tasks. The faults are realistic in shape, not sampled
  from a production system.
- Graders match strings in the final answer. A wrong answer that happens to contain the
  expected number would pass; the tasks avoid this where possible.
- Current models may handle raw errors well, leaving no gap. That would be reported as found.
- Offline tests use hand-written fixtures for the model side; they test the code, not the model.
- The pattern arm's `list_orders` result leaks the answer to t11 ("how many orders in
  total?"): it carries `total`, and its `what_to_change` text gives the remaining count, both
  on the first page (`pattern.py`, found in review on 2026-12-24). Measured impact is zero:
  the naive arm, which gets neither, passed t11 in every run on both models. The sweeps are
  not rerun; `tests/test_p1_tasks.py::test_pattern_payloads_leak_only_the_known_total` lists
  every task whose answer appears in a first-page pattern payload but not in the naive one.
- The naive baseline's error text was written by the author, so it could be a strawman. For
  example it returns `KeyError: '42'` for a format error, where a real API might say more. The
  Sonnet gap rests on t05 and t06 (5 runs, the naive agent concluded the sku did not exist
  after the KeyError) and t03 (1 run, gave up after a 429). Per-repetition spread is zero on
  Sonnet: naive passed 15, 15 and 15 of 18 per repetition, the pattern 17, 17 and 17.
- "No repeated call after a non-retryable error" is computed by
  `uv run python patterns/p1-tool-errors/repeats.py results/p1-tool-errors/raw/traces-<stem>`:
  0 in 54 runs per arm on both models.
