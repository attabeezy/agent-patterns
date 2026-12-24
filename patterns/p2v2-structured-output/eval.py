"""P2 v2 eval: prompt-only JSON, structured outputs, structured outputs plus validator.

Designed after the review of v1 (2026-12-24): every arm gets the same system prompt with the
labelling rules and all order records, so the arms differ only in output mode and the
validator-and-one-repair step.

Task success: all seven fields correct. Counters: fields_correct (of 7 per run),
invented_values (fields expected null but filled), schema_invalid, repairs,
clarification_correct. Offline by default; ``--live`` calls the Messages API.
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from agent_patterns import ledger
from agent_patterns.api_runner import ApiRun
from agent_patterns.estimate import RunEstimate, estimate_run, estimate_table
from agent_patterns.evalloop import SpendGuard, SpendStop, frozen, load_tasks
from agent_patterns.metrics import RunMetrics
from agent_patterns.results import build_results, git_commit, write_results
from agent_patterns.runner import DEV_MODEL, REPO_ROOT, load_live_env

from . import naive, pattern, structured
from .extract import SYSTEM_PROMPT, grade_record, schema_valid
from .schema import SCHEMA

STUDY = "p2v2-structured-output"
SCRIPT = "patterns/p2v2-structured-output/eval.py"
TASKS_PATH = Path(__file__).parent / "tasks.jsonl"
Extract = Callable[[Any, str, str], Awaitable[tuple[dict | None, ApiRun, dict]]]
ARMS: dict[str, Extract] = {
    "prompt_only": naive.extract,
    "structured": structured.extract,
    "validated": pattern.extract,
}
ASK_ABOVE_USD = 2.0


async def run_one(
    client: Any,
    task: dict[str, Any],
    arm: str,
    rep: int,
    model: str,
    outputs: list[dict[str, Any]] | None = None,
) -> RunMetrics:
    record, run, info = None, ApiRun(), {"repairs": 0}
    try:
        record, run, info = await ARMS[arm](client, task["email"], model)
    except Exception as exc:  # recorded so the batch continues and the ledger row is written
        run.error = f"{type(exc).__name__}: {exc}"
    g = grade_record(record, task["expected"])
    t = run.totals()
    valid = schema_valid(record)
    if outputs is not None:
        outputs.append(
            {
                "task_id": task["id"],
                "arm": arm,
                "rep": rep,
                "record": record,
                "reply_texts": [c.text for c in run.calls],
            }
        )
    return RunMetrics(
        task_id=task["id"],
        arm=arm,
        rep=rep,
        model=model,
        passed=valid and g["fields_correct"] == 7,
        subtype="error" if run.error else "success",
        is_error=bool(run.error),
        num_turns=len(run.calls),
        input_tokens=t["input_tokens"],
        output_tokens=t["output_tokens"],
        cache_read_tokens=t["cache_read_tokens"],
        cache_write_tokens=t["cache_write_tokens"],
        cost_usd=t["cost_usd"],
        duration_ms=t["latency_ms"],
        wall_ms=t["latency_ms"],
        tokens_source="api_usage",
        grade_detail=run.error
        or ("wrong: " + ",".join(g["wrong_fields"]) if g["wrong_fields"] else "ok"),
        counters={
            "fields_correct": g["fields_correct"],
            "invented_values": g["invented_values"],
            "schema_invalid": int(not valid),
            "repairs": info.get("repairs", 0),
            "clarification_correct": int(g["clarification_correct"]),
        },
    )


async def run_eval(
    client: Any,
    tasks: list[dict[str, Any]],
    model: str,
    runs_per_task: int,
    arms: list[str] | None = None,
    on_run: Callable[[RunMetrics], None] | None = None,
    guard: SpendGuard | None = None,
    outputs: list[dict[str, Any]] | None = None,
) -> list[RunMetrics]:
    out = []
    guard = guard or SpendGuard(None)
    for rep in range(runs_per_task):
        for task in tasks:
            for arm in arms or list(ARMS):
                try:
                    guard.check()
                except SpendStop:
                    return out
                m = await run_one(client, task, arm, rep, model, outputs)
                guard.add(m.cost_usd)
                out.append(m)
                if on_run:
                    on_run(m)
    return out


def estimate(tasks: list[dict[str, Any]], model: str = DEV_MODEL) -> dict[str, list[RunEstimate]]:
    """Character-based. One call per run (two for a repaired validated run, assumed for the
    tasks whose expected record needs clarification). No CLI overhead: plain Messages API."""
    import json

    schema_chars = len(json.dumps(SCHEMA))
    per_arm: dict[str, list[RunEstimate]] = {}
    for arm in ARMS:
        ests = []
        for t in tasks:
            base = (
                len(SYSTEM_PROMPT) + len(t["email"]) + (schema_chars if arm != "prompt_only" else 0)
            )
            turns = 2 if arm == "validated" and t["expected"]["needs_clarification"] else 1
            ests.append(
                estimate_run(base, 400, turns, output_tokens_per_turn=600, overhead_tokens=0)
            )
        per_arm[arm] = ests
    return per_arm


def plan_text(model: str, runs_per_task: int, task_ids: list[str] | None) -> str:
    tasks = [t for t in load_tasks(TASKS_PATH) if not task_ids or t["id"] in task_ids]
    return (
        f"P2 v2 plan: {len(tasks)} tasks x {runs_per_task} runs x {len(ARMS)} arms on {model}.\n"
        f"Estimated cost of the first 5 runs per arm (character-based, see estimate.py):\n"
        + estimate_table(estimate(tasks, model), 5)
        + f"\nPlanned runs per arm: {len(tasks) * runs_per_task}. "
        "Dry run only; pass --live to spend money."
    )


def run_live(
    *,
    model: str,
    runs_per_task: int,
    task_ids: list[str] | None,
    name: str,
    allow_over_2: bool = False,
    probe: bool = False,
    max_spend: float | None = None,
    results_dir: Path = REPO_ROOT / "results",
    ledger_path: Path = REPO_ROOT / "ledger.csv",
) -> Path:
    tasks = [t for t in load_tasks(TASKS_PATH) if not task_ids or t["id"] in task_ids]
    planned = sum(e.cost(model) for ests in estimate(tasks, model).values() for e in ests)
    planned *= runs_per_task
    if planned > ASK_ABOVE_USD and not allow_over_2:
        raise ledger.CapExceeded(f"estimated ${planned:.2f} > ${ASK_ABOVE_USD}: ask first")
    ledger.check_cap(ledger_path, planned_usd=planned, max_spend_usd=max_spend)
    commit = git_commit()
    key = load_live_env()["ANTHROPIC_API_KEY"]
    from anthropic import AsyncAnthropic

    client = AsyncAnthropic(api_key=key)
    done: list[RunMetrics] = []
    guard = SpendGuard(max_spend, planned_runs=len(tasks) * len(ARMS) * runs_per_task)
    outputs: list[dict[str, Any]] = []
    sweep = f"{STUDY}-{name}-{uuid.uuid4().hex[:6]}"
    try:
        asyncio.run(
            run_eval(
                client,
                tasks,
                model,
                runs_per_task,
                on_run=done.append,
                guard=guard,
                outputs=outputs,
            )
        )
    finally:
        if done:
            ledger.append_row(
                ledger_path,
                ledger.LedgerRow(
                    script=SCRIPT,
                    model=model,
                    calls=sum(r.num_turns or 0 for r in done),
                    input_tokens=sum(r.input_tokens for r in done),
                    output_tokens=sum(r.output_tokens for r in done),
                    cache_read_tokens=sum(r.cache_read_tokens for r in done),
                    cache_write_tokens=sum(r.cache_write_tokens for r in done),
                    cost_usd=sum(r.cost_usd for r in done),
                    cost_source="api_usage_x_price",
                    note=sweep,
                ),
            )
    doc = build_results(
        study=STUDY,
        script=SCRIPT,
        runs=done,
        arms=list(ARMS),
        n_tasks=len(tasks),
        n_runs_per_task=runs_per_task,
        probe=probe,
        commit=commit,
        frozen=frozen(TASKS_PATH),
    )
    doc |= {
        "spend_limit_usd": max_spend,
        "stopped_early": guard.stopped,
        "stop_reason": guard.reason,
        "projection_after_first_runs_usd": guard.projection,
    }
    path = write_results(doc, done, results_dir, name)
    import json

    with (path.parent / "raw" / f"{path.stem}-outputs.jsonl").open("w") as f:
        for o in outputs:
            f.write(json.dumps(o, sort_keys=True) + "\n")
    return path
