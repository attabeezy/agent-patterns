# P2 v1 (earlier study). Validation against order data the other arms did not have

**Problem.** Structured outputs guarantee JSON that matches the schema, not JSON that is
right. An extractor can fill an order id the email never mentions, accept 20 staplers from
an order of 2, or pick one side of a contradiction without flagging it.

**Pattern.** Keep structured outputs for shape, add a semantic validator for meaning
(ids must appear in the email, quantities and amounts within the order, required fields per
action, product matches the order), and give the model one repair attempt with the
validator's findings.

## Results

| Arm | Model | Date | Runs | Task success | Median turns | Cost (USD) | Fields correct (7 per run) | Invented values | Schema invalid |
|---|---|---|---|---|---|---|---|---|---|
| prompt_only | claude-haiku-5-5 | 2026-12-24 | 48 | 33 of 48 (69%) | 1.0 | 0.0084 | 321 | 0 | 0 |
| prompt_only | claude-sonnet-5-5 | 2026-12-24 | 48 | 33 of 48 (69%) | 1.0 | 0.1313 | 321 | 0 | 0 |
| structured | claude-haiku-5-5 | 2026-12-24 | 48 | 26 of 48 (54%) | 1.0 | 0.0077 | 314 | 0 | 0 |
| structured | claude-sonnet-5-5 | 2026-12-24 | 48 | 31 of 48 (65%) | 1.0 | 0.1235 | 319 | 0 | 0 |
| validated | claude-haiku-5-5 | 2026-12-24 | 48 | 37 of 48 (77%) | 1.0 | 0.0109 | 325 | 0 | 0 |
| validated | claude-sonnet-5-5 | 2026-12-24 | 48 | 43 of 48 (90%) | 1.0 | 0.1626 | 331 | 0 | 0 |

Frozen grading, the primary record for v1. **Not a fair comparison of the arms** (found in
review, 2026-12-24): only the validated arm saw the order table, through the validator, and the
expected `needs_clarification` labels were defined by the same validator (`tests/test_p2_tasks.py`).
On s09 to s12 prompt_only and structured were not given the data needed to check them:
prompt_only passed 5 of 12 on Haiku and 0 of 12 on Sonnet, structured 0 of 12 and 1 of 12,
validated 10 of 12 and 12 of 12. Without s09 to s12
(subset made after the review): Haiku 28, 26, 27 of 36, Sonnet 33, 30, 31 of 36, so the
validated arm has no advantage. Without the ambiguous s05, s08 and s14 (subset made after
seeing results): Haiku 30, 25, 37 of 39, Sonnet 27, 25, 37 of 39. See the main README and
`results/p2-structured-output/regrade/`. The fair study is P2 v2
(`patterns/p2v2-structured-output/`).
Source: `results/p2-structured-output/2026-12-24-haiku-sweep.json` and `2026-12-24-sonnet-sweep.json`, rendered by `uv run patterns demo`.

## How it works

    email (tasks.jsonl) -> Messages API (same system prompt in all arms)
        prompt_only: "reply with only the JSON object"  -> parse text
        structured:  output_config.format = json_schema -> parse text
        validated:   structured -> validator.py -> problems? one repair turn -> parse text
    record -> per-field comparison with the expected record (written before the arms)

16 tasks: 6 clean, 4 with missing information, 3 contradictory, 3 out of range. Every expected
record passes the validator, and sets `needs_clarification` exactly when the validator has
something to flag (`tests/test_p2_tasks.py`). That coupling is the flaw described above: the
labels follow the validator, and only one arm has it.

## Run it

    uv run patterns eval p2             # plan and cost estimate, no calls
    uv run patterns eval p2 --live      # costs money; checks ledger.csv against the cap

## Limitations

- The validator encodes this shop's rules; it is the part you rewrite for your own domain.
- Field accuracy uses exact matches after light normalization; a correct address written
  differently counts as wrong.
- Two models (Haiku 5.5 and Sonnet 5.5), 3 runs per task per arm.
