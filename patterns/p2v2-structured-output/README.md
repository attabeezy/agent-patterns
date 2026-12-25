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

## How it works

    email + same system prompt (rules + all order records) in every arm
        prompt_only: "reply with only the JSON object"  -> parse text
        structured:  output_config.format = json_schema -> parse text
        validated:   structured -> validator.py -> problems? one repair turn -> parse text
    record -> per-field comparison with the hand-written expected record

Core of the validated arm (`pattern.py`, trimmed):

```python
async def extract(client, email, model):
    messages = [{"role": "user", "content": email}]
    kwargs = dict(
        model=model,
        max_tokens=MAX_TOKENS,
        system=SYSTEM_PROMPT,
        output_config={"format": {"type": "json_schema", "schema": SCHEMA}},
    )
    call = await create(client, messages=messages, **kwargs)
    record = parse_json(call.text)
    problems = blocking_problems(record, email) if record else ["reply was not a JSON object"]
    if not problems:
        return record
    messages += [
        {"role": "assistant", "content": call.text},
        {
            "role": "user",
            "content": "A validator found these problems with your JSON:\n- "
            + "\n- ".join(problems)
            + "\nReturn the corrected JSON.",
        },
    ]
    call2 = await create(client, messages=messages, **kwargs)
    return parse_json(call2.text)  # one repair, then accept what comes back
```

## When to use it

Structured outputs when code consumes the JSON and a parse failure is costly. A semantic
validator when values must agree with data the model may misread or not see: ids that must
exist, quantities and amounts within limits.

## When not to

On these tasks, with the data and rules in the prompt, neither added anything over prompt-only
JSON on Haiku 5.5 or Sonnet 5.5. If the model already has the data and the inputs are as clean
as these, the extra call path is cost without measured benefit.

## Trade-offs

- Structured outputs send the schema with every call (more input tokens) and constrain the
  reply; prompt-only JSON is cheaper but can fail to parse (it did not here).
- The validator costs a second call only when it finds a problem (never here), and it encodes
  one shop's rules: it is the part you rewrite for your own domain.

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
