"""Deterministic fault injection for the P1 tools.

Each fault carries two renderings of the same failure: ``raw`` (the exception text a typical
implementation would surface) and structured fields (cause, retryable, what to change). The
naive arm shows ``raw``; the pattern arm shows the fields. Both arms see the same faults on
the same calls, so only the error presentation differs.

Injected faults fire on fixed call numbers per tool (1-based), never at random.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ToolFault(Exception):
    kind: str  # timeout, rate_limit, malformed_input, not_found
    raw: str
    cause: str
    retryable: bool
    what_to_change: str
    details: dict[str, Any] = field(default_factory=dict)

    def __str__(self) -> str:
        return self.raw


def timeout(tool: str) -> ToolFault:
    return ToolFault(
        kind="timeout",
        raw="TimeoutError: timed out",
        cause=f"the inventory service did not answer {tool} within 5 s",
        retryable=True,
        what_to_change="nothing is wrong with your input; retry the same call",
    )


def rate_limit(tool: str) -> ToolFault:
    return ToolFault(
        kind="rate_limit",
        raw="HTTPError: 429 Client Error: Too Many Requests",
        cause=f"too many {tool} calls in a short window",
        retryable=True,
        what_to_change="nothing is wrong with your input; retry the same call",
        details={"retry_after_seconds": 1},
    )


def malformed(field_name: str, got: str, expected: str) -> ToolFault:
    return ToolFault(
        kind="malformed_input",
        raw=f"KeyError: {got!r}",
        cause=f"{field_name} {got!r} is not in the expected format",
        retryable=True,
        what_to_change=f"call again with {field_name} in the format {expected}",
        details={"field": field_name, "got": got, "expected": expected},
    )


def not_found(field_name: str, value: str) -> ToolFault:
    return ToolFault(
        kind="not_found",
        raw=f"KeyError: {value!r}",
        cause=f"no record has {field_name} {value!r}",
        retryable=False,
        what_to_change="do not retry; tell the user this record does not exist",
        details={"field": field_name, "got": value},
    )


INJECTABLE = {"timeout", "rate_limit", "empty_result"}


@dataclass
class FaultPlan:
    """Faults per tool by call number, e.g. {"get_stock": {1: "timeout", 2: "timeout"}}."""

    by_tool: dict[str, dict[int, str]] = field(default_factory=dict)
    calls: dict[str, int] = field(default_factory=dict)

    @classmethod
    def from_task(cls, faults: list[dict[str, Any]]) -> FaultPlan:
        plan = cls()
        for f in faults:
            if f["fault"] not in INJECTABLE:
                raise ValueError(f"not an injectable fault: {f['fault']}")
            for n in f["on_calls"]:
                plan.by_tool.setdefault(f["tool"], {})[int(n)] = f["fault"]
        return plan

    def next_fault(self, tool: str) -> str | None:
        """Count this call and return the fault scheduled for it, if any."""
        self.calls[tool] = self.calls.get(tool, 0) + 1
        return self.by_tool.get(tool, {}).get(self.calls[tool])

    def raise_if_scheduled(self, tool: str) -> str | None:
        """Raise timeout or rate_limit faults; return 'empty_result' for the caller to apply."""
        fault = self.next_fault(tool)
        if fault == "timeout":
            raise timeout(tool)
        if fault == "rate_limit":
            raise rate_limit(tool)
        return fault
