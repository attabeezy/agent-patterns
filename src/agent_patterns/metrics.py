"""Run metrics from SDK messages: pass rate, turns, tokens, cost, latency.

Run-level numbers come from ResultMessage. Tokens come from ``model_usage`` (summed over
models) when present: in live runs on 2026-12-23 the top-level ``usage`` reported 4 input
tokens where ``model_usage`` reported 1,226, and only ``model_usage`` reproduces
``total_cost_usd`` from the price table. The per-message fallback sums usage once per
unique message_id, because the SDK emits several AssistantMessages per API turn that share
one id and repeat its usage.
"""

from __future__ import annotations

import json
import statistics
from dataclasses import asdict, dataclass, field
from typing import Any

from claude_agent_sdk import AssistantMessage, ToolResultBlock, ToolUseBlock, UserMessage

from agent_patterns.runner import RunRecord
from agent_patterns.trace import tool_result_text

USAGE_KEYS = {
    "input_tokens": "input_tokens",
    "output_tokens": "output_tokens",
    "cache_read_input_tokens": "cache_read_tokens",
    "cache_creation_input_tokens": "cache_write_tokens",
}


def _usage_to_counts(usage: dict[str, Any] | None) -> dict[str, int]:
    usage = usage or {}
    return {ours: int(usage.get(theirs) or 0) for theirs, ours in USAGE_KEYS.items()}


MODEL_USAGE_KEYS = {
    "inputTokens": "input_tokens",
    "outputTokens": "output_tokens",
    "cacheReadInputTokens": "cache_read_tokens",
    "cacheCreationInputTokens": "cache_write_tokens",
}


def sum_model_usage(model_usage: dict[str, Any]) -> dict[str, int]:
    total = dict.fromkeys(MODEL_USAGE_KEYS.values(), 0)
    for per_model in model_usage.values():
        for theirs, ours in MODEL_USAGE_KEYS.items():
            total[ours] += int(per_model.get(theirs) or 0)
    return total


def sum_usage_by_message_id(messages: list[Any]) -> dict[str, int]:
    """Sum AssistantMessage usage, counting each message_id once."""
    seen: set[str] = set()
    total = dict.fromkeys(USAGE_KEYS.values(), 0)
    for i, msg in enumerate(messages):
        if not isinstance(msg, AssistantMessage) or not msg.usage:
            continue
        key = msg.message_id or f"__no_id_{i}"
        if key in seen:
            continue
        seen.add(key)
        for k, v in _usage_to_counts(msg.usage).items():
            total[k] += v
    return total


@dataclass
class ToolCall:
    name: str
    args: dict[str, Any]
    is_error: bool | None = None
    result_text: str | None = None

    def key(self) -> str:
        return self.name + json.dumps(self.args, sort_keys=True)


def tool_calls(messages: list[Any], strip_prefix: str = "") -> list[ToolCall]:
    """Pair tool_use blocks with their results, in call order."""
    calls: dict[str, ToolCall] = {}
    order: list[str] = []
    for msg in messages:
        if isinstance(msg, AssistantMessage):
            for b in msg.content:
                if isinstance(b, ToolUseBlock):
                    name = (
                        b.name[len(strip_prefix) :] if b.name.startswith(strip_prefix) else b.name
                    )
                    calls[b.id] = ToolCall(name, b.input)
                    order.append(b.id)
        elif isinstance(msg, UserMessage) and not isinstance(msg.content, str):
            for b in msg.content:
                if isinstance(b, ToolResultBlock) and b.tool_use_id in calls:
                    calls[b.tool_use_id].is_error = bool(b.is_error)
                    calls[b.tool_use_id].result_text = tool_result_text(b.content)
    return [calls[i] for i in order]


def repeated_failing_calls(calls: list[ToolCall]) -> int:
    """Calls that repeat an earlier failed call exactly (same tool, same args) and fail again."""
    failed: set[str] = set()
    count = 0
    for c in calls:
        if c.is_error:
            if c.key() in failed:
                count += 1
            failed.add(c.key())
    return count


@dataclass
class RunMetrics:
    task_id: str
    arm: str
    rep: int
    model: str
    passed: bool
    subtype: str | None
    is_error: bool
    num_turns: int | None
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    cache_write_tokens: int
    cost_usd: float
    duration_ms: int | None
    wall_ms: int
    tokens_source: str
    grade_detail: str = ""
    counters: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def run_metrics(
    record: RunRecord,
    *,
    arm: str,
    rep: int,
    passed: bool,
    grade_detail: str = "",
    counters: dict[str, int] | None = None,
) -> RunMetrics:
    res = record.result
    if res is not None and res.model_usage:
        counts, source = sum_model_usage(res.model_usage), "model_usage"
    elif res is not None and res.usage:
        counts, source = _usage_to_counts(res.usage), "result_message"
    else:
        counts, source = sum_usage_by_message_id(record.messages), "per_message_id"
    return RunMetrics(
        task_id=record.task_id,
        arm=arm,
        rep=rep,
        model=record.model,
        passed=passed,
        subtype=res.subtype if res else None,
        is_error=bool(res.is_error) if res else True,
        num_turns=res.num_turns if res else None,
        cost_usd=float(res.total_cost_usd or 0.0) if res else 0.0,
        duration_ms=res.duration_ms if res else None,
        wall_ms=record.wall_ms,
        tokens_source=source,
        grade_detail=grade_detail,
        counters=dict(counters or {}),
        **counts,
    )


def aggregate(runs: list[RunMetrics]) -> dict[str, Any]:
    """Raw counts plus derived values. Derived values are recomputable from the counts."""
    turns = [r.num_turns for r in runs if r.num_turns is not None]
    latency = [r.duration_ms for r in runs if r.duration_ms is not None]
    counters: dict[str, int] = {}
    for r in runs:
        for k, v in r.counters.items():
            counters[k] = counters.get(k, 0) + v
    passes = sum(r.passed for r in runs)
    return {
        "runs": len(runs),
        "passes": passes,
        "errors": sum(r.is_error for r in runs),
        "turns": turns,
        "median_turns": statistics.median(turns) if turns else None,
        "max_turns": max(turns) if turns else None,
        "input_tokens": sum(r.input_tokens for r in runs),
        "output_tokens": sum(r.output_tokens for r in runs),
        "cache_read_tokens": sum(r.cache_read_tokens for r in runs),
        "cache_write_tokens": sum(r.cache_write_tokens for r in runs),
        "cost_usd": round(sum(r.cost_usd for r in runs), 6),
        "latency_ms": latency,
        "median_latency_ms": statistics.median(latency) if latency else None,
        "counters": counters,
    }


def format_rate(k: int, n: int) -> str:
    """'41 of 45 (91%)'. Below 10 runs the count is still shown beside the rate."""
    if n == 0:
        return "not run"
    return f"{k} of {n} ({round(100 * k / n)}%)"
