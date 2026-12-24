"""Write result files per _shared/RESULTS_FORMAT.md."""

from __future__ import annotations

import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_patterns.metrics import RunMetrics, aggregate
from agent_patterns.runner import REPO_ROOT


def git_commit(repo: Path = REPO_ROOT) -> str:
    """Short sha, with -dirty if code differs from HEAD. Outputs (results/, ledger.csv) are
    ignored: a sweep run after another sweep in the same tree uses the same code."""
    try:
        sha = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=repo,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        dirty = subprocess.run(
            ["git", "status", "--porcelain", "--", ".", ":!results", ":!ledger.csv"],
            cwd=repo,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        return sha + ("-dirty" if dirty else "")
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def build_results(
    *,
    study: str,
    script: str,
    runs: list[RunMetrics],
    arms: list[str],
    n_tasks: int,
    n_runs_per_task: int,
    frozen: bool = False,
    held_out: bool = False,
    probe: bool = False,
    date: str | None = None,
    commit: str | None = None,
) -> dict[str, Any]:
    models = sorted({r.model for r in runs})
    rows = []
    summary = {}
    for arm in arms:
        arm_runs = [r for r in runs if r.arm == arm]
        agg = aggregate(arm_runs)
        rows.append({"arm": arm, "models": sorted({r.model for r in arm_runs}), **agg})
        summary[arm] = {
            "pass": f"{agg['passes']}/{agg['runs']}",
            "median_turns": agg["median_turns"],
            "max_turns": agg["max_turns"],
            "cost_usd": agg["cost_usd"],
            "median_latency_ms": agg["median_latency_ms"],
            **agg["counters"],
        }
    return {
        "study": study,
        "script": script,
        "git_commit": commit or git_commit(),
        "date": date or datetime.now(UTC).date().isoformat(),
        "models": models,
        "provider": "anthropic",
        "n_tasks": n_tasks,
        "n_runs_per_task": n_runs_per_task,
        "arms": arms,
        "frozen": frozen,
        "held_out": held_out,
        "probe": probe,
        "cost_usd": round(sum(r.cost_usd for r in runs), 6),
        "rows": rows,
        "summary": summary,
    }


def write_results(
    doc: dict[str, Any], runs: list[RunMetrics], results_dir: Path, name: str
) -> Path:
    """Write <dir>/<study>/<date>-<name>.json, raw per-run JSONL, and the rendered table."""
    from agent_patterns.report import render_study

    study_dir = Path(results_dir) / doc["study"]
    (study_dir / "raw").mkdir(parents=True, exist_ok=True)
    stem = f"{doc['date']}-{name}"
    path = study_dir / f"{stem}.json"
    path.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n")
    with (study_dir / "raw" / f"{stem}.jsonl").open("w") as f:
        for r in runs:
            f.write(json.dumps(r.to_dict(), sort_keys=True) + "\n")
    (study_dir / f"{name}.md").write_text(render_study(doc["study"], doc) + "\n")
    return path
