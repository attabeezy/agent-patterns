# P2 v2. Structured output with validation, same order data in every arm

Designed after the review of P2 v1 (2026-12-24). In v1 only the validated arm could see the
order table and the labels came from the validator, so v1 measured access to order data. v2
gives every arm the same system prompt: the labelling rules and all eight order records
(`extract.py`, `store.py`). The arms differ only in output mode and in the validator with one
repair turn.

## Results

| Arm | Model | Date | Runs | Task success | Median turns | Cost (USD) | Fields correct (7 per run) | Invented values | Schema invalid |
|---|---|---|---|---|---|---|---|---|---|
| prompt_only | claude-haiku-5-5 | 2026-12-24 | 48 | 48 of 48 (100%) | 1.0 | 0.0101 | 336 | 0 | 0 |
| prompt_only | claude-sonnet-5-5 | 2026-12-25 | 48 | 48 of 48 (100%) | 1.0 | 0.1350 | 336 | 0 | 0 |
| structured | claude-haiku-5-5 | 2026-12-24 | 48 | 48 of 48 (100%) | 1.0 | 0.0112 | 336 | 0 | 0 |
| structured | claude-sonnet-5-5 | 2026-12-25 | 48 | 48 of 48 (100%) | 1.0 | 0.1643 | 336 | 0 | 0 |
| validated | claude-haiku-5-5 | 2026-12-24 | 48 | 48 of 48 (100%) | 1.0 | 0.0113 | 336 | 0 | 0 |
| validated | claude-sonnet-5-5 | 2026-12-25 | 48 | 48 of 48 (100%) | 1.0 | 0.1638 | 336 | 0 | 0 |

Frozen tasks, frozen grading. Every arm passed 48 of 48 on both models, with 0 repairs, 0
invented values and 0 schema-invalid records. On these tasks, once every arm has the order data
and the rules, structured outputs and the validator add nothing measurable over prompt-only
JSON. The tasks may be too easy to separate the arms.
Source: `results/p2v2-structured-output/2026-12-24-haiku-sweep.json` and `2026-12-25-sonnet-sweep.json`, rendered by `uv run patterns demo`.

## Tasks

16 hand-written tasks (`tasks.jsonl`): 5 clean, 4 missing information, 2 out of range, 3 wrong
reference (order belongs to another customer, order does not exist, product not in the order),
2 contradictory (one self-correction, one undecided). Each expected record has a
`label_reason` written from the rules in `extract.RULES`, not from the validator. The tests
check only that the validator never rejects a correct record, and v15 (undecided action) needs
clarification although the validator finds nothing. Tasks were committed and frozen
(`FROZEN`) before any v2 run.

## Run it

    uv run patterns eval p2v2             # plan and cost estimate, no calls
    uv run patterns eval p2v2 --live      # costs money; checks ledger.csv against the cap

## Limitations

- 16 tasks, all passed by every arm: a ceiling, not evidence that the arms are equal on harder
  input.
- The rules in the prompt settle the ambiguous cases from v1, which also makes the tasks
  easier.
