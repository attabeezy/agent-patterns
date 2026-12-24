# P2. Structured output with validation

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
| structured | claude-haiku-5-5 | 2026-12-24 | 48 | 26 of 48 (54%) | 1.0 | 0.0077 | 314 | 0 | 0 |
| validated | claude-haiku-5-5 | 2026-12-24 | 48 | 37 of 48 (77%) | 1.0 | 0.0109 | 325 | 0 | 0 |

16 tasks x 3 runs per arm. Commit c791f9c. Frozen: True.

Haiku 5.5, frozen tasks. The validator's repair fixed out-of-range and product-mismatch cases (10 of 12 runs on s09 to s12, against 0 of 12 for structured outputs alone); over-flagging `needs_clarification` remains the main error in every arm.
Source: `results/p2-structured-output/2026-12-24-haiku-sweep.json`, rendered by `uv run patterns demo`.

## How it works

    email (tasks.jsonl) -> Messages API (same system prompt in all arms)
        prompt_only: "reply with only the JSON object"  -> parse text
        structured:  output_config.format = json_schema -> parse text
        validated:   structured -> validator.py -> problems? one repair turn -> parse text
    record -> per-field comparison with the expected record (written before the arms)

16 tasks: 6 clean, 4 with missing information, 3 contradictory, 3 out of range. Every expected
record passes the validator, and sets `needs_clarification` exactly when the validator has
something to flag (`tests/test_p2_tasks.py`).

## Run it

    uv run patterns eval p2             # plan and cost estimate, no calls
    uv run patterns eval p2 --live      # costs money; checks ledger.csv against the cap

## Limitations

- The validator encodes this shop's rules; it is the part you rewrite for your own domain.
- Field accuracy uses exact matches after light normalization; a correct address written
  differently counts as wrong.
- One model (Haiku 5.5), 3 runs per task per arm.
