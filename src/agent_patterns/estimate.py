"""Offline cost estimate for planned live runs, from character counts.

Token counts are estimated as characters / 4. They are not tokenizer counts. The model's
output per turn (text, tool calls and adaptive thinking) and the Agent SDK CLI's own prompt
overhead cannot be measured offline; they are explicit assumptions printed with the estimate.
Replace this with measured numbers after the first 5 live runs.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from claude_agent_sdk import SdkMcpTool

from agent_patterns.prices import PRICES_PER_MTOK, chars_to_tokens, cost_usd

ASSUMED_OUTPUT_TOKENS_PER_TURN = 300
ASSUMED_CLI_OVERHEAD_TOKENS = 2000


def tool_schema_chars(tools: list[SdkMcpTool[Any]]) -> int:
    total = 0
    for t in tools:
        schema = t.input_schema if isinstance(t.input_schema, dict) else str(t.input_schema)
        total += len(
            json.dumps(
                {"name": t.name, "description": t.description, "input_schema": schema}, default=str
            )
        )
    return total


@dataclass
class RunEstimate:
    input_tokens: int
    output_tokens: int

    def cost(self, model: str) -> float:
        return cost_usd(model, self.input_tokens, self.output_tokens)


def estimate_run(
    base_chars: int,
    result_chars_per_turn: float,
    model_turns: int,
    output_tokens_per_turn: int = ASSUMED_OUTPUT_TOKENS_PER_TURN,
    overhead_tokens: int = ASSUMED_CLI_OVERHEAD_TOKENS,
) -> RunEstimate:
    """Each model turn re-reads the whole history; no caching is assumed (upper side)."""
    base = chars_to_tokens("x" * base_chars) + overhead_tokens
    per_turn_growth = chars_to_tokens("x" * int(result_chars_per_turn)) + output_tokens_per_turn
    input_tokens = sum(base + k * per_turn_growth for k in range(model_turns))
    return RunEstimate(input_tokens, output_tokens_per_turn * model_turns)


def estimate_table(per_arm: dict[str, list[RunEstimate]], n_runs: int = 5) -> str:
    """Markdown table: cost of the first n_runs per arm on each priced model."""
    lines = [
        "| Arm | Mean input tokens/run | Mean output tokens/run | "
        + " | ".join(f"{m}, {n_runs} runs" for m in PRICES_PER_MTOK)
        + " |",
        "|---|---|---|" + "---|" * len(PRICES_PER_MTOK),
    ]
    total = dict.fromkeys(PRICES_PER_MTOK, 0.0)
    for arm, ests in per_arm.items():
        mean_in = sum(e.input_tokens for e in ests) / len(ests)
        mean_out = sum(e.output_tokens for e in ests) / len(ests)
        cells = []
        for m in PRICES_PER_MTOK:
            c = cost_usd(m, int(mean_in), int(mean_out)) * n_runs
            total[m] += c
            cells.append(f"${c:.4f}")
        lines.append(f"| {arm} | {mean_in:,.0f} | {mean_out:,.0f} | " + " | ".join(cells) + " |")
    lines.append("| total | | | " + " | ".join(f"${total[m]:.4f}" for m in PRICES_PER_MTOK) + " |")
    return "\n".join(lines)
