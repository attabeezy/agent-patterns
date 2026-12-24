"""Re-apply the current text grader to a saved sweep, from its committed traces.

Only runs that failed solely on the final-answer text check are re-checked, with the task's
original (frozen) expectations; runs that failed on effects, errors or alternatives are left
as they were. The original result file is never modified: the regrade is written to
results/<study>/regrade/ and is not picked up as a headline by the report.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from agent_patterns.graders import check_text
from agent_patterns.metrics import RunMetrics
from agent_patterns.results import build_results

TEXT_PROBLEMS = ("missing '", "none of ", "forbidden '")


def final_text(trace_path: Path) -> str:
    for line in Path(trace_path).read_text().splitlines():
        rec = json.loads(line)
        if rec["type"] == "result":
            return rec.get("result") or ""
    return ""


def text_only_failure(detail: str) -> bool:
    parts = [p.strip() for p in detail.split(";") if p.strip()]
    return bool(parts) and all(p.startswith(TEXT_PROBLEMS) for p in parts)


def regrade(
    results_json: Path,
    tasks_path: Path,
    note: str,
    corrections: dict[str, Any] | None = None,
    suffix: str = "regraded",
) -> tuple[dict[str, Any], Path]:
    """``corrections`` maps task id -> {"expect": ..., "reason": ...}. A corrected expectation
    replaces the frozen one for this regrade only, for every arm alike; tasks.jsonl is not
    touched."""
    results_json = Path(results_json)
    doc = json.loads(results_json.read_text())
    stem = results_json.stem
    study_dir = results_json.parent
    tasks = {
        t["id"]: t
        for t in (json.loads(x) for x in Path(tasks_path).read_text().splitlines() if x.strip())
    }
    traces = study_dir / "raw" / f"traces-{stem}"
    runs, changed = [], []
    for line in (study_dir / "raw" / f"{stem}.jsonl").read_text().splitlines():
        r = RunMetrics(**json.loads(line))
        task = tasks[r.task_id]
        if not r.passed and text_only_failure(r.grade_detail) and not task.get("alternatives"):
            text = final_text(traces / f"{r.task_id}-{r.arm}-{r.rep}.jsonl")
            expect = (corrections or {}).get(r.task_id, {}).get("expect", task["expect"])
            ok, detail = check_text(text, expect)
            if ok:
                changed.append(f"{r.task_id}-{r.arm}-{r.rep}")
                r.passed, r.grade_detail = True, f"regraded ok (was: {r.grade_detail})"
        runs.append(r)
    new = build_results(
        study=doc["study"],
        script="src/agent_patterns/regrade.py",
        runs=runs,
        arms=doc["arms"],
        n_tasks=doc["n_tasks"],
        n_runs_per_task=doc["n_runs_per_task"],
        frozen=doc["frozen"],
        date=doc["date"],
    )
    new |= {
        "regraded_from": str(results_json.name),
        "regrade_note": note,
        "changed_runs": changed,
        "original_git_commit": doc["git_commit"],
    }
    out = study_dir / "regrade" / f"{stem}-{suffix}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(new, indent=2, sort_keys=True) + "\n")
    with (study_dir / "regrade" / f"{stem}-{suffix}.jsonl").open("w") as f:
        for r in runs:
            f.write(json.dumps(r.to_dict(), sort_keys=True) + "\n")
    return new, out


def subset(results_json: Path, exclude: list[str], note: str) -> tuple[dict[str, Any], Path]:
    """Recompute a sweep's table without some tasks (from its raw runs). Written to regrade/."""
    results_json = Path(results_json)
    doc = json.loads(results_json.read_text())
    study_dir = results_json.parent
    runs = [
        RunMetrics(**json.loads(x))
        for x in (study_dir / "raw" / f"{results_json.stem}.jsonl").read_text().splitlines()
    ]
    runs = [r for r in runs if r.task_id not in exclude]
    new = build_results(
        study=doc["study"],
        script="src/agent_patterns/regrade.py",
        runs=runs,
        arms=doc["arms"],
        n_tasks=len({r.task_id for r in runs}),
        n_runs_per_task=doc["n_runs_per_task"],
        frozen=doc["frozen"],
        date=doc["date"],
    )
    new |= {
        "subset_of": results_json.name,
        "excluded_tasks": exclude,
        "subset_note": note,
        "original_git_commit": doc["git_commit"],
    }
    out = study_dir / "regrade" / f"{results_json.stem}-excluding-{'-'.join(exclude)}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(new, indent=2, sort_keys=True) + "\n")
    return new, out
