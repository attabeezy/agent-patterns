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
) -> list[RunMetrics]:
    out: list[RunMetrics] = []
    for task in tasks:
        for arm, make_spec in arms.items():
            for rep in range(runs_per_task):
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
                if on_run:
                    on_run(m)
    return out
