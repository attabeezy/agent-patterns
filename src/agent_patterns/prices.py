"""Price table and cost helpers.

Prices are USD per million tokens, checked 2026-12-23 (DECISIONS.md, "Verified facts").
Haiku 5.5 prices apply to prompts up to 100K tokens; this project stays far below that.
"""

from __future__ import annotations

PRICES_PER_MTOK: dict[str, dict[str, float]] = {
    # cache_read: checked against the CLI's per-model costUSD in every trace (2026-12-25):
    # Haiku 0.1x input, Sonnet 5.5 0.05x input ($0.10, cut from $0.20).
    "claude-haiku-5-5": {"input": 0.10, "output": 0.50, "cache_read": 0.01},
    "claude-sonnet-5-5": {"input": 2.00, "output": 10.00, "cache_read": 0.10},
}
CACHE_WRITE_MULT = 1.25  # 5-minute TTL

CHARS_PER_TOKEN = 4  # rough offline estimate, not a tokenizer


def chars_to_tokens(text: str) -> int:
    """Character-based token estimate (len / 4, rounded up). Offline planning only."""
    return -(-len(text) // CHARS_PER_TOKEN)


def cost_usd(
    model: str,
    input_tokens: int,
    output_tokens: int,
    cache_read_tokens: int = 0,
    cache_write_tokens: int = 0,
) -> float:
    """Cost from token counts and the price table. Raises KeyError for unknown models."""
    p = PRICES_PER_MTOK[model]
    total = (
        input_tokens * p["input"]
        + output_tokens * p["output"]
        + cache_read_tokens * p["cache_read"]
        + cache_write_tokens * p["input"] * CACHE_WRITE_MULT
    )
    return total / 1_000_000
