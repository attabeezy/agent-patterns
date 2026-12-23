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
| prompt_only | not run | not run | not run | not run | not run | not run | not run | not run | not run |
| structured | not run | not run | not run | not run | not run | not run | not run | not run | not run |
| validated | not run | not run | not run | not run | not run | not run | not run | not run | not run |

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
- Not run live yet.
