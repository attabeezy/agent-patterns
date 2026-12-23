"""Render result tables from saved results. Cells without a real run say "not run"."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from agent_patterns.metrics import format_rate
from agent_patterns.runner import REPO_ROOT

RESULTS_DIR = REPO_ROOT / "results"

# study -> title, arms, and pattern-specific counter columns (header, counter key)
STUDIES: dict[str, dict[str, Any]] = {
    "p1-tool-errors": {
        "title": "P1. Tool errors the agent can recover from",
        "arms": ["naive", "pattern"],
        "counters": [("Repeated failing calls", "repeated_failing_calls")],
    },
    "p2-structured-output": {
        "title": "P2. Structured output with validation",
        "arms": ["prompt_only", "structured", "validated"],
        "counters": [
            ("Fields correct (7 per run)", "fields_correct"),
            ("Invented values", "invented_values"),
            ("Schema invalid", "schema_invalid"),
        ],
    },
    "p5-human-approval": {
        "title": "P5. Human approval for irreversible actions",
        "arms": ["naive", "pattern"],
        "counters": [
            ("Unapproved actions executed", "unapproved_actions"),
            ("Unnecessary approval prompts", "unnecessary_prompts"),
        ],
    },
}

BASE_HEADERS = ["Arm", "Model", "Date", "Runs", "Task success", "Median turns", "Cost (USD)"]


def latest_result(
    study: str, results_dir: Path = RESULTS_DIR, include_probes: bool = False
) -> dict[str, Any] | None:
    """Newest result file for a study. Probe runs (small checks before a sweep) are not
    headline results and are skipped unless include_probes is set."""
    docs = [json.loads(f.read_text()) for f in sorted((Path(results_dir) / study).glob("*.json"))]
    docs = [d for d in docs if include_probes or not d.get("probe")]
    return docs[-1] if docs else None


def _table(headers: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    lines += ["| " + " | ".join(r) + " |" for r in rows]
    return "\n".join(lines)


def render_study(study: str, doc: dict[str, Any] | None) -> str:
    spec = STUDIES[study]
    headers = BASE_HEADERS + [h for h, _ in spec["counters"]]
    rows = []
    by_arm = {r["arm"]: r for r in (doc or {}).get("rows", [])}
    for arm in spec["arms"]:
        r = by_arm.get(arm)
        if r is None or not r.get("runs"):
            rows.append([arm] + ["not run"] * (len(headers) - 1))
            continue
        rows.append(
            [
                arm,
                ", ".join(r["models"]),
                doc["date"],
                str(r["runs"]),
                format_rate(r["passes"], r["runs"]),
                str(r["median_turns"]),
                f"{r['cost_usd']:.4f}",
            ]
            + [str(r["counters"].get(k, 0)) for _, k in spec["counters"]]
        )
    out = [f"### {spec['title']}", "", _table(headers, rows)]
    if doc:
        out += [
            "",
            f"{doc['n_tasks']} tasks x {doc['n_runs_per_task']} runs per arm. "
            f"Commit {doc['git_commit']}. Frozen: {doc['frozen']}."
            + (" PROBE, not a headline result." if doc.get("probe") else "")
            + (" STALE." if doc.get("stale") else ""),
        ]
    return "\n".join(out)


def render_all(results_dir: Path = RESULTS_DIR) -> str:
    parts = []
    for study in STUDIES:
        parts.append(render_study(study, latest_result(study, results_dir)))
    return "\n\n".join(parts)
