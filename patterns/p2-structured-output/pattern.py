"""Arm 3, structured outputs plus a semantic validator with one repair attempt.

The schema guarantees shape; the validator checks meaning against the email and the order
table (invented ids, out-of-range quantities and amounts, missing required fields, a product
that is not in the order). If it finds problems the record cannot carry as they are, the
model gets one chance to fix them.
"""

from __future__ import annotations

import json
from typing import Any

from agent_patterns.api_runner import ApiRun, create

from .extract import MAX_TOKENS, SYSTEM_PROMPT, parse_json
from .structured import OUTPUT_CONFIG
from .validator import blocking_problems

ARM = "validated"


async def extract(client: Any, email: str, model: str) -> tuple[dict | None, ApiRun, dict]:
    run = ApiRun()
    messages: list[dict[str, Any]] = [{"role": "user", "content": email}]
    kwargs = dict(
        model=model, max_tokens=MAX_TOKENS, system=SYSTEM_PROMPT, output_config=OUTPUT_CONFIG
    )
    call = await create(client, messages=messages, **kwargs)
    run.calls.append(call)
    record = parse_json(call.text)
    problems = blocking_problems(record, email) if record else ["reply was not a JSON object"]
    if not problems:
        return record, run, {"repairs": 0, "problems": []}
    messages += [
        {"role": "assistant", "content": call.text},
        {
            "role": "user",
            "content": (
                "A validator found these problems with your JSON:\n- "
                + "\n- ".join(problems)
                + "\nReturn the corrected JSON. Use null for values the email does not state, and "
                "set needs_clarification when something cannot be resolved from the email."
            ),
        },
    ]
    call2 = await create(client, messages=messages, **kwargs)
    run.calls.append(call2)
    repaired = parse_json(call2.text)
    return (
        repaired,
        run,
        {"repairs": 1, "problems": problems, "first_record": json.dumps(record, sort_keys=True)},
    )
