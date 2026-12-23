"""Pattern arm: structured tool errors and results.

Every failure says what happened (cause), whether retrying can help (retryable) and what to
change. Empty and partial results say so explicitly instead of leaving the model to infer it.
Same tools, same faults, same system prompt as the naive arm.
"""

from __future__ import annotations

from typing import Any

from agent_patterns.runner import AgentSpec

from . import faults as F
from .tools import PAGE_SIZE, SERVER_NAME, SYSTEM_PROMPT, Outcome, ToolEnv, make_tools, text_result

ARM = "pattern"


def format_fault(fault: F.ToolFault) -> dict[str, Any]:
    return text_result(
        {
            "ok": False,
            "error": fault.kind,
            "cause": fault.cause,
            "retryable": fault.retryable,
            "what_to_change": fault.what_to_change,
            **fault.details,
        },
        is_error=True,
    )


def format_outcome(outcome: Outcome | F.ToolFault) -> dict[str, Any]:
    if isinstance(outcome, F.ToolFault):
        return format_fault(outcome)
    if outcome.empty:
        if outcome.empty_cause == "index_rebuilding":
            cause = "the search index returned no rows while it is being rebuilt"
            change = "retry the same query once"
        else:
            first = outcome.query.split()[0] if outcome.query.split() else outcome.query
            cause = f"no product name contains {outcome.query!r}"
            change = f"search matches part of the name; try one distinctive word, e.g. {first!r}"
        return text_result(
            {
                "ok": True,
                "items": [],
                "empty": True,
                "cause": cause,
                "retryable": True,
                "what_to_change": change,
            }
        )
    if outcome.tool == "list_orders":
        payload: dict[str, Any] = {"ok": True, "items": outcome.data, "total": outcome.total}
        if outcome.partial:
            remaining = outcome.total - _seen(outcome)
            payload |= {
                "partial": True,
                "next_cursor": outcome.next_cursor,
                "what_to_change": (
                    f"this page is incomplete: {remaining} more orders; call list_orders again "
                    f"with cursor={outcome.next_cursor!r}"
                ),
            }
        else:
            payload["partial"] = False
        return text_result(payload)
    return text_result({"ok": True, "result": outcome.data})


def _seen(outcome: Outcome) -> int:
    page = int(outcome.next_cursor[1:]) - 1 if outcome.next_cursor else 1
    return min(outcome.total, (page - 1) * PAGE_SIZE + len(outcome.data))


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
