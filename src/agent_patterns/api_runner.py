"""Messages API calls for patterns that do not need an agent loop (P2).

The client is injected: live code passes ``anthropic.AsyncAnthropic``, tests pass a fake
that returns hand-written responses. Content is read by block type, never ``content[0]``.
No temperature, top_p or assistant prefill is sent (rejected by current models).
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from agent_patterns.prices import cost_usd


@dataclass
class ApiCall:
    text: str
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    cache_write_tokens: int
    stop_reason: str | None
    model: str
    latency_ms: int

    def cost(self) -> float:
        return cost_usd(
            self.model,
            self.input_tokens,
            self.output_tokens,
            self.cache_read_tokens,
            self.cache_write_tokens,
        )


@dataclass
class ApiRun:
    calls: list[ApiCall] = field(default_factory=list)
    error: str | None = None

    def totals(self) -> dict[str, Any]:
        return {
            "input_tokens": sum(c.input_tokens for c in self.calls),
            "output_tokens": sum(c.output_tokens for c in self.calls),
            "cache_read_tokens": sum(c.cache_read_tokens for c in self.calls),
            "cache_write_tokens": sum(c.cache_write_tokens for c in self.calls),
            "cost_usd": sum(c.cost() for c in self.calls),
            "latency_ms": sum(c.latency_ms for c in self.calls),
        }


def response_text(response: Any) -> str:
    return "".join(b.text for b in response.content if getattr(b, "type", None) == "text")


async def create(client: Any, **kwargs: Any) -> ApiCall:
    for banned in ("temperature", "top_p", "top_k"):
        if banned in kwargs:
            raise ValueError(f"{banned} is rejected by current models; do not send it")
    msgs = kwargs.get("messages", [])
    if msgs and msgs[-1].get("role") == "assistant":
        raise ValueError("assistant prefill is rejected by current models")
    start = time.monotonic()
    resp = await client.messages.create(**kwargs)
    u = resp.usage
    return ApiCall(
        text=response_text(resp),
        input_tokens=int(getattr(u, "input_tokens", 0) or 0),
        output_tokens=int(getattr(u, "output_tokens", 0) or 0),
        cache_read_tokens=int(getattr(u, "cache_read_input_tokens", 0) or 0),
        cache_write_tokens=int(getattr(u, "cache_creation_input_tokens", 0) or 0),
        stop_reason=getattr(resp, "stop_reason", None),
        model=kwargs["model"],
        latency_ms=int((time.monotonic() - start) * 1000),
    )


class FakeClient:
    """Test double for ``AsyncAnthropic``: returns scripted response texts in order and
    records every request. Usage numbers are invented fixture values."""

    def __init__(self, texts: list[str], usage: tuple[int, int] = (300, 80)):
        self.texts = list(texts)
        self.requests: list[dict[str, Any]] = []
        self.usage = usage
        self.messages = self

    async def create(self, **kwargs: Any) -> Any:
        from types import SimpleNamespace

        self.requests.append(kwargs)
        if not self.texts:
            raise AssertionError("FakeClient ran out of scripted responses")
        text = self.texts.pop(0)
        return SimpleNamespace(
            content=[
                SimpleNamespace(type="thinking", thinking="(fixture)"),
                SimpleNamespace(type="text", text=text),
            ],
            usage=SimpleNamespace(
                input_tokens=self.usage[0],
                output_tokens=self.usage[1],
                cache_read_input_tokens=0,
                cache_creation_input_tokens=0,
            ),
            stop_reason="end_turn",
        )
