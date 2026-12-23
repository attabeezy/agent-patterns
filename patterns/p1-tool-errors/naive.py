"""Naive arm: the common approach. Tool errors surface as raw exception text, results as the
raw API payload."""

from __future__ import annotations

from typing import Any

from agent_patterns.runner import AgentSpec

from . import faults as F
from .tools import SERVER_NAME, SYSTEM_PROMPT, Outcome, ToolEnv, make_tools, text_result

ARM = "naive"


def format_outcome(outcome: Outcome | F.ToolFault) -> dict[str, Any]:
    if isinstance(outcome, F.ToolFault):
        return text_result(f"Error: {outcome.raw}", is_error=True)
    if outcome.tool == "list_orders":
        return text_result({"items": outcome.data, "next_cursor": outcome.next_cursor})
    return text_result(outcome.data)


def make_spec(task: dict[str, Any], model: str, max_turns: int, budget: float):
    env = ToolEnv(plan=F.FaultPlan.from_task(task.get("faults", [])))
    spec = AgentSpec(
        config_id=f"p1-{ARM}",
        system_prompt=SYSTEM_PROMPT,
        server_name=SERVER_NAME,
        tools=make_tools(env, format_outcome),
        model=model,
        max_turns=max_turns,
        max_budget_usd=budget,
    )
    return spec, env
