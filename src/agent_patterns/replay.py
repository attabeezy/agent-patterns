"""Offline driver for hand-written scripted fixtures. Test use only.

A fixture scripts the model's side of a conversation (text and tool calls per turn). This
driver turns it into the SDK message types and, unlike a static recording, executes each
scripted tool call for real: PreToolUse hooks from the options run first, then the tool
handler. So the pattern code (tools, faults, hooks) is exercised offline while only the
model's decisions are fixed. Fixture numbers (usage, cost, duration) are invented by hand
and must never be reported as results.

Approximation of the CLI, checked against live runs on 2026-12-23 (CLI bundled with
claude-agent-sdk 0.2.204, see results/p5-human-approval/checks/): hook matchers are matched
with ``re.fullmatch`` on the full tool name; a ``deny`` decision becomes an error tool result
"PreToolUse:<tool> hook error: <reason>" and the handler is skipped; a hook that raises under
``on_failure="block"`` blocks the call with an error tool result and the run continues (with
``on_failure`` unset the exception propagates, which the CLI would treat as no decision).
"""

from __future__ import annotations

import json
import re
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ResultMessage,
    TextBlock,
    ToolResultBlock,
    ToolUseBlock,
    UserMessage,
)

from agent_patterns.runner import AgentSpec

FIXTURE_USAGE = {"input_tokens": 100, "output_tokens": 20}


def load_fixture(path: Path) -> dict[str, Any]:
    data = json.loads(Path(path).read_text())
    if "fixture" not in data.get("_label", "").lower():
        raise ValueError(f"{path} is not labelled as a fixture")
    return data


async def _run_pre_tool_hooks(
    options: ClaudeAgentOptions, full_name: str, args: dict[str, Any], tool_use_id: str
) -> str | None:
    """Return a deny reason, or None if the call may proceed."""
    for matcher in (options.hooks or {}).get("PreToolUse", []):
        if matcher.matcher not in (None, "", "*") and not re.fullmatch(matcher.matcher, full_name):
            continue
        for hook in matcher.hooks:
            hook_input = {
                "session_id": "fixture-session",
                "transcript_path": "",
                "cwd": "",
                "hook_event_name": "PreToolUse",
                "tool_name": full_name,
                "tool_input": args,
                "tool_use_id": tool_use_id,
            }
            prefix = f"PreToolUse:{full_name} hook error: "
            try:
                out = await hook(hook_input, tool_use_id, {"signal": None})
            except Exception:
                if matcher.on_failure == "block":
                    return prefix + '[callback]: failed; blocking because onFailure is "block"'
                raise
            specific = (out or {}).get("hookSpecificOutput") or {}
            if specific.get("permissionDecision") == "deny":
                return prefix + specific.get("permissionDecisionReason", "denied by hook")
    return None


def scripted_stream(fixture: dict[str, Any]):
    """Return a StreamFactory that plays ``fixture`` and executes its tool calls."""

    async def stream(
        prompt: str, options: ClaudeAgentOptions, spec: AgentSpec
    ) -> AsyncIterator[Any]:
        handlers = {t.name: t.handler for t in spec.tools}
        turns = fixture["turns"]
        final_text = ""
        for i, turn in enumerate(turns):
            msg_id = f"fixture_msg_{i}"
            usage = turn.get("usage", FIXTURE_USAGE)
            blocks: list[Any] = []
            if turn.get("text"):
                blocks.append(TextBlock(text=turn["text"]))
                final_text = turn["text"]
            calls = []
            for j, call in enumerate(turn.get("tool_calls", [])):
                full = f"mcp__{spec.server_name}__{call['name']}"
                block = ToolUseBlock(id=f"fixture_tu_{i}_{j}", name=full, input=call["input"])
                blocks.append(block)
                calls.append(block)
            # The SDK emits one AssistantMessage per content block, sharing message_id and usage.
            for block in blocks:
                yield AssistantMessage(
                    content=[block], model=spec.model, usage=usage, message_id=msg_id
                )
            for block in calls:
                deny = await _run_pre_tool_hooks(options, block.name, block.input, block.id)
                if deny is not None:
                    content: Any = [{"type": "text", "text": deny}]
                    is_error = True
                else:
                    out = await handlers[spec.short_name(block.name)](block.input)
                    content = out.get("content")
                    is_error = bool(out.get("is_error"))
                yield UserMessage(
                    content=[ToolResultBlock(block.id, content=content, is_error=is_error)]
                )
        res = fixture.get("result", {})
        yield ResultMessage(
            subtype=res.get("subtype", "success"),
            duration_ms=res.get("duration_ms", 1000),
            duration_api_ms=res.get("duration_api_ms", 900),
            is_error=res.get("is_error", False),
            num_turns=res.get("num_turns", len(turns)),
            session_id="fixture-session",
            total_cost_usd=res.get("total_cost_usd", 0.0),
            usage=res.get("usage"),
            result=final_text,
            terminal_reason="completed",
        )

    return stream
