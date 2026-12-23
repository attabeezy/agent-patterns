"""Arm 1, prompt-only JSON: ask for JSON in the prompt and parse the text."""

from __future__ import annotations

from typing import Any

from agent_patterns.api_runner import ApiRun, create

from .extract import MAX_TOKENS, SYSTEM_PROMPT, parse_json

ARM = "prompt_only"


async def extract(client: Any, email: str, model: str) -> tuple[dict | None, ApiRun, dict]:
    run = ApiRun()
    call = await create(
        client,
        model=model,
        max_tokens=MAX_TOKENS,
        system=SYSTEM_PROMPT + " Reply with only the JSON object.",
        messages=[{"role": "user", "content": email}],
    )
    run.calls.append(call)
    return parse_json(call.text), run, {"repairs": 0}
