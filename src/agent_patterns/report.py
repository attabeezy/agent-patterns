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
    "p2v2-structured-output": {
        "title": "P2 v2. Structured output with validation, same order data in every arm",
        "summary": "P2 (v2)",
        "arms": ["prompt_only", "structured", "validated"],
        "counters": [
            ("Fields correct (7 per run)", "fields_correct"),
            ("Invented values", "invented_values"),
            ("Schema invalid", "schema_invalid"),
        ],
    },
    "p2-structured-output": {
        "title": "P2. Structured output with validation",
        "summary": (
            "P2 v1 (earlier study: validation against order data the other arms did not have)"
        ),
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


def latest_results(study: str, results_dir: Path = RESULTS_DIR) -> list[dict[str, Any]]:
    """Newest non-probe result per model set, oldest model first (so Haiku before Sonnet)."""
    docs = [json.loads(f.read_text()) for f in sorted((Path(results_dir) / study).glob("*.json"))]
    newest: dict[tuple[str, ...], dict[str, Any]] = {}
    for d in docs:
        if not d.get("probe"):
            newest[tuple(d["models"])] = d
    return sorted(newest.values(), key=lambda d: (d["date"], d["models"]))


def render_study(study: str, doc: dict[str, Any] | list[dict[str, Any]] | None) -> str:
    """One table per study; one row per arm and result file (one per model)."""
    spec = STUDIES[study]
    docs = [d for d in (doc if isinstance(doc, list) else [doc]) if d]
    headers = BASE_HEADERS + [h for h, _ in spec["counters"]]
    rows = []
    for arm in spec["arms"]:
        found = False
        for d in docs:
            r = {x["arm"]: x for x in d.get("rows", [])}.get(arm)
            if r is None or not r.get("runs"):
                continue
            found = True
            rows.append(
                [
                    arm,
                    ", ".join(r["models"]),
                    d["date"],
                    str(r["runs"]),
                    format_rate(r["passes"], r["runs"]),
                    str(r["median_turns"]),
                    f"{r['cost_usd']:.4f}",
                ]
                + [str(r["counters"].get(k, 0)) for _, k in spec["counters"]]
            )
        if not found:
            rows.append([arm] + ["not run"] * (len(headers) - 1))
    out = [f"### {spec['title']}", "", _table(headers, rows)]
    for d in docs:
        out += [
            "",
            f"{', '.join(d['models'])}: {d['n_tasks']} tasks x {d['n_runs_per_task']} runs per "
            f"arm. Commit {d['git_commit']}. Frozen: {d['frozen']}."
            + (" PROBE, not a headline result." if d.get("probe") else "")
            + (" STALE." if d.get("stale") else ""),
        ]
    return "\n".join(out)


def render_all(results_dir: Path = RESULTS_DIR) -> str:
    parts = []
    for study in STUDIES:
        parts.append(render_study(study, latest_results(study, results_dir)))
    return "\n\n".join(parts)


def render_summary(results_dir: Path = RESULTS_DIR) -> str:
    """Front-page table: frozen grading, one row per pattern and model. The last arm of each
    study is the pattern; the others are the baselines."""
    headers = [
        "Pattern",
        "Model",
        "Date",
        "Tasks x runs",
        "Without the pattern",
        "With the pattern",
    ]
    rows = []
    for study, spec in STUDIES.items():
        for d in latest_results(study, results_dir):
            by_arm = {r["arm"]: r for r in d["rows"]}

            def cell(arm: str, by_arm: dict[str, Any] = by_arm) -> str:
                r = by_arm.get(arm)
                if not r or not r.get("runs"):
                    return f"{arm}: not run"
                return f"{arm} {format_rate(r['passes'], r['runs'])}"

            rows.append(
                [
                    spec.get("summary", spec["title"].split(".")[0]),
                    ", ".join(d["models"]),
                    d["date"],
                    f"{d['n_tasks']} x {d['n_runs_per_task']}",
                    "; ".join(cell(a) for a in spec["arms"][:-1]),
                    cell(spec["arms"][-1]),
                ]
            )
    return _table(headers, rows)
