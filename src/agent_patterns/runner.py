"""Run one task through the Claude Agent SDK.

Every run sets model, max_turns and max_budget_usd, uses a custom system prompt string and
exposes only the pattern's own in-process MCP tools (no built-in Claude Code tools, no
filesystem settings). The live path calls ``claude_agent_sdk.query``; tests inject a fake
message stream instead (see ``replay.py``), so no test starts a real query.
"""

from __future__ import annotations

import os
import time
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ResultMessage,
    SdkMcpTool,
    TextBlock,
    create_sdk_mcp_server,
)

from agent_patterns.trace import TraceWriter, canonical_sha256, sha256_text

DEV_MODEL = "claude-haiku-5-5"
FINAL_MODEL = "claude-sonnet-5-5"
REPO_ROOT = Path(__file__).resolve().parents[2]


@dataclass
class AgentSpec:
    """Everything that defines one arm's agent for one run."""

    config_id: str
    system_prompt: str
    server_name: str
    tools: list[SdkMcpTool[Any]]
    model: str = DEV_MODEL
    max_turns: int = 12
    max_budget_usd: float = 0.05
    hooks: dict[str, list[Any]] | None = None

    def tool_names(self) -> list[str]:
        return [f"mcp__{self.server_name}__{t.name}" for t in self.tools]

    def short_name(self, full_name: str) -> str:
        prefix = f"mcp__{self.server_name}__"
        return full_name[len(prefix) :] if full_name.startswith(prefix) else full_name


def build_options(spec: AgentSpec, env: dict[str, str] | None = None) -> ClaudeAgentOptions:
    """Options used for live runs. The fake stream receives the same object."""
    if spec.max_turns is None or spec.max_budget_usd is None:
        raise ValueError("max_turns and max_budget_usd must always be set")
    server = create_sdk_mcp_server(name=spec.server_name, version="1.0.0", tools=spec.tools)
    return ClaudeAgentOptions(
        model=spec.model,
        max_turns=spec.max_turns,
        max_budget_usd=spec.max_budget_usd,
        system_prompt=spec.system_prompt,
        mcp_servers={spec.server_name: server},
        strict_mcp_config=True,
        tools=[],  # no built-in Claude Code tools
        allowed_tools=spec.tool_names(),
        permission_mode="dontAsk",  # anything not pre-approved is denied, never prompts
        setting_sources=[],  # ignore user/project settings and their hooks
        hooks=spec.hooks,
        env=env or {},
    )


StreamFactory = Callable[[str, ClaudeAgentOptions, AgentSpec], AsyncIterator[Any]]


def live_stream(prompt: str, options: ClaudeAgentOptions, spec: AgentSpec) -> AsyncIterator[Any]:
    """The real Agent SDK call. Only reached from live entry points."""
    from claude_agent_sdk import query

    return query(prompt=prompt, options=options)


def load_live_env(dotenv_path: Path | None = None) -> dict[str, str]:
    """Load the API key from .env at the start of a live command. Never at import time."""
    from dotenv import dotenv_values

    values = dotenv_values(dotenv_path or REPO_ROOT / ".env")
    key = values.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise RuntimeError("ANTHROPIC_API_KEY missing: copy .env.example to .env and fill it in")
    return {"ANTHROPIC_API_KEY": key}


@dataclass
class RunRecord:
    run_id: str
    task_id: str
    config_id: str
    model: str
    messages: list[Any] = field(default_factory=list)
    result: ResultMessage | None = None
    wall_ms: int = 0
    error: str | None = None
    trace: TraceWriter | None = None

    def final_text(self) -> str:
        if self.result is not None and self.result.result:
            return self.result.result
        for msg in reversed(self.messages):
            if isinstance(msg, AssistantMessage):
                text = "".join(b.text for b in msg.content if isinstance(b, TextBlock))
                if text:
                    return text
        return ""


async def run_task(
    prompt: str,
    spec: AgentSpec,
    *,
    task_id: str,
    run_id: str,
    stream: StreamFactory = live_stream,
    env: dict[str, str] | None = None,
) -> RunRecord:
    """Run one task and collect every message. Errors are recorded, not raised."""
    options = build_options(spec, env)
    trace = TraceWriter(run_id)
    trace.add(
        {
            "type": "run_start",
            "task_id": task_id,
            "config_id": spec.config_id,
            "model": spec.model,
            "max_turns": spec.max_turns,
            "max_budget_usd": spec.max_budget_usd,
            "system_prompt_sha256": sha256_text(spec.system_prompt),
            "tools": [
                {"name": n, "description_sha256": sha256_text(t.description)}
                for n, t in zip(spec.tool_names(), spec.tools, strict=True)
            ],
            "tools_sha256": canonical_sha256(spec.tool_names()),
            "prompt": prompt,
            "sdk_version": _sdk_version(),
        }
    )
    record = RunRecord(run_id, task_id, spec.config_id, spec.model, trace=trace)
    start = time.monotonic()
    try:
        async for msg in stream(prompt, options, spec):
            record.messages.append(msg)
            trace.add_message(msg)
            if isinstance(msg, ResultMessage):
                record.result = msg
    except Exception as exc:  # recorded so a batch can continue and still write its ledger row
        record.error = f"{type(exc).__name__}: {exc}"
        trace.add({"type": "error", "where": "sdk", "message": record.error})
    record.wall_ms = int((time.monotonic() - start) * 1000)
    return record


def _sdk_version() -> str:
    from claude_agent_sdk import __version__

    return __version__
