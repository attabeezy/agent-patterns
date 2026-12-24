"""Arm 2, structured outputs: the API constrains the reply to the JSON Schema."""

from __future__ import annotations

from typing import Any

from agent_patterns.api_runner import ApiRun, create

from .extract import MAX_TOKENS, SYSTEM_PROMPT, parse_json
from .schema import SCHEMA

ARM = "structured"
OUTPUT_CONFIG = {"format": {"type": "json_schema", "schema": SCHEMA}}


async def extract(client: Any, email: str, model: str) -> tuple[dict | None, ApiRun, dict]:
    run = ApiRun()
    call = await create(
        client,
        model=model,
        max_tokens=MAX_TOKENS,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": email}],
        output_config=OUTPUT_CONFIG,
    )
    run.calls.append(call)
    return parse_json(call.text), run, {"repairs": 0}
