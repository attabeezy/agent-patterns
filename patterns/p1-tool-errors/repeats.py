"""Count calls that repeat a call which failed with a non-retryable error.

A tool error is transient if it is a timeout or a rate limit (raw text ``TimeoutError`` or
``429``, structured ``"error": "timeout"`` or ``"rate_limit"``). Any other error (KeyError,
not found, malformed input) cannot succeed if the same call is made again. A repeat is a call
with the same tool and the same arguments (args_sha256) as an earlier call in the run whose
result was such an error.

    uv run python patterns/p1-tool-errors/repeats.py results/p1-tool-errors/raw/traces-<stem>
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

TRANSIENT = ("TimeoutError", "429", '"error": "timeout"', '"error": "rate_limit"')


def is_transient(content: str) -> bool:
    return any(t in content for t in TRANSIENT)


def repeats_after_non_retryable(trace: Path) -> int:
    calls: dict[str, str] = {}  # tool_use_id -> key
    failed: set[str] = set()
    count = 0
    for line in Path(trace).read_text().splitlines():
        r = json.loads(line)
        if r["type"] == "tool_call":
            key = f"{r['tool_name']}:{r['args_sha256']}"
            if key in failed:
                count += 1
            calls[r["tool_use_id"]] = key
        elif r["type"] == "tool_result" and r.get("is_error"):
            if not is_transient(r.get("content", "")):
                failed.add(calls.get(r["tool_use_id"], ""))
    return count


def summarize(traces_dir: Path) -> Counter:
    out: Counter = Counter()
    for f in sorted(Path(traces_dir).glob("*.jsonl")):
        arm = f.stem.split("-")[1]
        out[arm] += repeats_after_non_retryable(f)
        out[f"{arm}_runs"] += 1
    return out


if __name__ == "__main__":
    for d in sys.argv[1:]:
        c = summarize(Path(d))
        arms = sorted(k for k in c if not k.endswith("_runs"))
        print(Path(d).name, ", ".join(f"{a}: {c[a]} in {c[a + '_runs']} runs" for a in arms))
