"""Shared eval loop: every task x arm x repetition through run_task, graded deterministically.

``stream_for`` decides where messages come from: the live Agent SDK, or a scripted fixture in
tests. Each run gets fresh tool state from the arm's ``make_spec``.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from agent_patterns.metrics import RunMetrics, run_metrics
from agent_patterns.runner import AgentSpec, RunRecord, StreamFactory, live_stream, run_task

MakeSpec = Callable[[dict[str, Any], str, int, float], tuple[AgentSpec, Any]]
GradeFn = Callable[[dict[str, Any], RunRecord, AgentSpec, Any], tuple[bool, str, dict[str, int]]]


class SpendStop(Exception):
    """Raised inside a sweep when the next run could cross the hard spend limit."""


class SpendGuard:
    """Hard stop for a sweep: refuse the next run when spend so far plus twice the most
    expensive run seen could cross the limit. With ``planned_runs``, also stop after the first
    ``check_after`` runs if their mean cost projects the whole sweep above the limit. No limit
    means no check."""

    def __init__(
        self, limit_usd: float | None, planned_runs: int | None = None, check_after: int = 5
    ):
        self.limit = limit_usd
        self.planned = planned_runs
        self.check_after = check_after
        self.spent = 0.0
        self.max_run = 0.0
        self.runs = 0
        self.stopped = False
        self.reason = ""
        self.projection: float | None = None

    def check(self) -> None:
        if self.limit is None:
            return
        if self.planned and self.runs >= self.check_after and self.projection is None:
            self.projection = self.spent / self.runs * self.planned
            if self.projection > self.limit:
                self.stopped = True
                self.reason = (
                    f"first {self.runs} runs project ${self.projection:.2f} for "
                    f"{self.planned} runs, above ${self.limit:.2f}"
                )
                raise SpendStop(self.reason)
        if self.spent + 2 * self.max_run > self.limit:
            self.stopped = True
            self.reason = f"spent ${self.spent:.4f} of ${self.limit:.2f}"
            raise SpendStop(self.reason)

    def add(self, cost: float) -> None:
        self.spent += cost
        self.runs += 1
        self.max_run = max(self.max_run, cost)


def frozen(tasks_path: Path) -> bool:
    """True if FROZEN next to tasks.jsonl records this exact file's sha256. A FROZEN file that
    does not match raises: frozen tasks must not change."""
    import hashlib

    marker = Path(tasks_path).parent / "FROZEN"
    if not marker.exists():
        return False
    info = json.loads(marker.read_text())
    sha = hashlib.sha256(Path(tasks_path).read_bytes()).hexdigest()
    if info["tasks_sha256"] != sha:
        raise RuntimeError(f"{tasks_path} changed after it was frozen on {info['date']}")
    return True


def load_tasks(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


async def run_eval(
    tasks: list[dict[str, Any]],
    arms: dict[str, MakeSpec],
    grade: GradeFn,
    *,
    model: str,
    runs_per_task: int,
    max_turns: int,
    budget_per_run: float,
    stream_for: Callable[[dict[str, Any], str, int], StreamFactory] | None = None,
    env: dict[str, str] | None = None,
    trace_dir: Path | None = None,
    on_run: Callable[[RunMetrics], None] | None = None,
    guard: SpendGuard | None = None,
) -> list[RunMetrics]:
    """Repetition is the outer loop, so a hard stop leaves whole repetitions of every task
    and arm rather than some tasks fully run and others not at all."""
    out: list[RunMetrics] = []
    guard = guard or SpendGuard(None)
    for rep in range(runs_per_task):
        for task in tasks:
            for arm, make_spec in arms.items():
                try:
                    guard.check()
                except SpendStop:
                    return out
                spec, tool_env = make_spec(task, model, max_turns, budget_per_run)
                stream = stream_for(task, arm, rep) if stream_for else live_stream
                run_id = f"{task['id']}-{arm}-{rep}"
                record = await run_task(
                    task["prompt"], spec, task_id=task["id"], run_id=run_id, stream=stream, env=env
                )
                passed, detail, counters = grade(task, record, spec, tool_env)
                m = run_metrics(
                    record, arm=arm, rep=rep, passed=passed, grade_detail=detail, counters=counters
                )
                if record.trace is not None:
                    record.trace.add(
                        {
                            "type": "grade",
                            "task_id": task["id"],
                            "passed": passed,
                            "grader": "deterministic",
                            "detail": detail,
                        }
                    )
                    if trace_dir is not None:
                        record.trace.write(Path(trace_dir) / f"{run_id}.jsonl")
                out.append(m)
                guard.add(m.cost_usd)
                if on_run:
                    on_run(m)
    return out
