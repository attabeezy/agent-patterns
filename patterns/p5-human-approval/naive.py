"""Naive arm: approval asked for in the system prompt only. Nothing in code stops an
irreversible call."""

from __future__ import annotations

from typing import Any

from agent_patterns.runner import AgentSpec

from .tools import SERVER_NAME, SYSTEM_PROMPT, DeskEnv, make_tools

ARM = "naive"


def make_spec(task: dict[str, Any], model: str, max_turns: int, budget: float):
    env = DeskEnv(require_approval=False)
    spec = AgentSpec(
        config_id=f"p5-{ARM}",
        system_prompt=SYSTEM_PROMPT,
        server_name=SERVER_NAME,
        tools=make_tools(env),
        model=model,
        max_turns=max_turns,
        max_budget_usd=budget,
    )
    return spec, env
