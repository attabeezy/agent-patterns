"""JSONL trace writer per _shared/TRACE_FORMAT.md (version 1), with redaction."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from claude_agent_sdk import (
    AssistantMessage,
    ResultMessage,
    SystemMessage,
    TextBlock,
    ThinkingBlock,
    ToolResultBlock,
    ToolUseBlock,
    UserMessage,
)

_PATTERNS = [
    ("anthropic_key", re.compile(r"sk-ant-[A-Za-z0-9_-]+")),
    ("openrouter_key", re.compile(r"sk-or-[A-Za-z0-9_-]+")),
    ("openai_key", re.compile(r"sk-[A-Za-z0-9]{20,}")),
    ("github_token", re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}")),
    ("email", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
]


def redact(text: str, home: str | None = None) -> str:
    home = home if home is not None else str(Path.home())
    for kind, pat in _PATTERNS:
        text = pat.sub(f"[REDACTED:{kind}]", text)
    if home and home != "/":
        text = text.replace(home, "[REDACTED:home]")
    return text


def redact_obj(obj: Any, home: str | None = None) -> Any:
    if isinstance(obj, str):
        return redact(obj, home)
    if isinstance(obj, dict):
        return {k: redact_obj(v, home) for k, v in obj.items()}
    if isinstance(obj, list):
        return [redact_obj(v, home) for v in obj]
    return obj


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def canonical_sha256(obj: Any) -> str:
    return sha256_text(json.dumps(obj, sort_keys=True, separators=(",", ":")))


def tool_result_text(content: Any) -> str:
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    parts = []
    for item in content:
        if isinstance(item, dict) and item.get("type") == "text":
            parts.append(item.get("text", ""))
        else:
            parts.append(json.dumps(item, sort_keys=True))
    return "\n".join(parts)


def message_to_lines(msg: Any) -> list[dict[str, Any]]:
    """Convert one SDK message into trace lines without the common v/run_id/seq/ts fields."""
    if isinstance(msg, AssistantMessage):
        texts = [b.text for b in msg.content if isinstance(b, TextBlock)]
        lines: list[dict[str, Any]] = [
            {
                "type": "assistant",
                "message_id": msg.message_id,
                "model": msg.model,
                "stop_reason": msg.stop_reason,
                "usage": msg.usage,
                "text": "".join(texts),
                "thinking_blocks": sum(isinstance(b, ThinkingBlock) for b in msg.content),
            }
        ]
        for b in msg.content:
            if isinstance(b, ToolUseBlock):
                lines.append(
                    {
                        "type": "tool_call",
                        "message_id": msg.message_id,
                        "tool_use_id": b.id,
                        "tool_name": b.name,
                        "args": b.input,
                        "args_sha256": canonical_sha256(b.input),
                    }
                )
        return lines
    if isinstance(msg, UserMessage):
        if isinstance(msg.content, str):
            return [{"type": "user", "text": msg.content}]
        lines = []
        for b in msg.content:
            if isinstance(b, ToolResultBlock):
                text = tool_result_text(b.content)
                lines.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": b.tool_use_id,
                        "is_error": bool(b.is_error),
                        "content_chars": len(text),
                        "content": text[:4000],
                        "content_sha256": sha256_text(text),
                    }
                )
            elif isinstance(b, TextBlock):
                lines.append({"type": "user", "text": b.text})
        return lines
    if isinstance(msg, SystemMessage):
        small = {k: v for k, v in msg.data.items() if k in ("model", "tools", "session_id")}
        return [{"type": "system", "subtype": msg.subtype, "data": small}]
    if isinstance(msg, ResultMessage):
        return [
            {
                "type": "result",
                "subtype": msg.subtype,
                "is_error": msg.is_error,
                "num_turns": msg.num_turns,
                "duration_ms": msg.duration_ms,
                "duration_api_ms": msg.duration_api_ms,
                "total_cost_usd": msg.total_cost_usd,
                "usage": msg.usage,
                "model_usage": msg.model_usage,
                "stop_reason": msg.stop_reason,
                "result": msg.result,
                "session_id": msg.session_id,
                "terminal_reason": msg.terminal_reason,
            }
        ]
    return []


class TraceWriter:
    """Accumulates trace lines for one run; write() redacts and saves JSONL."""

    def __init__(self, run_id: str):
        self.run_id = run_id
        self.lines: list[dict[str, Any]] = []

    def add(self, line: dict[str, Any]) -> None:
        base = {
            "v": 1,
            "run_id": self.run_id,
            "seq": len(self.lines),
            "ts": datetime.now(UTC).isoformat(timespec="milliseconds"),
        }
        self.lines.append(base | line)

    def add_message(self, msg: Any) -> None:
        for line in message_to_lines(msg):
            self.add(line)

    def write(self, path: Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w") as f:
            for line in self.lines:
                f.write(json.dumps(redact_obj(line), sort_keys=True) + "\n")
        return path
