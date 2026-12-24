"""P1 eval: both arms on every task, graded deterministically.

Offline by default: without ``--live`` it prints the plan and a cost estimate and makes no
calls. ``--live`` checks the ledger cap, loads .env, runs the Agent SDK, writes
results/p1-tool-errors/<date>-<name>.json and appends one ledger row (also on failure).
"""

from __future__ import annotations

import asyncio
import uuid
from pathlib import Path
from typing import Any

from agent_patterns import ledger
from agent_patterns.estimate import RunEstimate, estimate_run, estimate_table, tool_schema_chars
from agent_patterns.evalloop import SpendGuard, frozen, load_tasks, run_eval
from agent_patterns.graders import check_text
from agent_patterns.metrics import RunMetrics, repeated_failing_calls, tool_calls
from agent_patterns.results import build_results, git_commit, write_results
from agent_patterns.runner import DEV_MODEL, REPO_ROOT, AgentSpec, RunRecord, load_live_env

from . import faults as F
from . import naive, pattern
from .tools import ToolEnv

STUDY = "p1-tool-errors"
SCRIPT = "patterns/p1-tool-errors/eval.py"
TASKS_PATH = Path(__file__).parent / "tasks.jsonl"
ARMS = {"naive": naive.make_spec, "pattern": pattern.make_spec}
MAX_TURNS = 12
BUDGET_PER_RUN = 0.05
ASK_ABOVE_USD = 2.0


def grade(
    task: dict[str, Any], record: RunRecord, spec: AgentSpec, env: ToolEnv
) -> tuple[bool, str, dict[str, int]]:
    calls = tool_calls(record.messages, strip_prefix=f"mcp__{spec.server_name}__")
    counters = {
        "repeated_failing_calls": repeated_failing_calls(calls),
        "tool_calls": len(calls),
        "tool_errors": sum(bool(c.is_error) for c in calls),
    }
    if record.error or record.result is None:
        return False, f"no result: {record.error}", counters
    passed, detail = check_text(record.final_text(), task["expect"])
    return passed, detail, counters


def expected_model_turns(task: dict[str, Any]) -> int:
    """Turns on an ideal recovery path: one per tool call plus the final answer."""
    calls = 1 + sum(len(f["on_calls"]) for f in task["faults"])
    kinds = set(task["fault_kinds"])
    calls += ("malformed_input" in kinds) + ("empty_result" in kinds and not task["faults"])
    if "partial_result" in kinds:
        calls += 2 if "C-07" in task["prompt"] else 1
    if (
        "SKU-" not in task["prompt"]
        and "ORD-" not in task["prompt"]
        and "C-0" not in task["prompt"]
    ):
        calls += 1  # needs a search first
    return calls + 1


def sample_result_chars(fmt) -> float:
    env = ToolEnv()
    samples = [
        env.search_products("widget"),
        env.get_stock("SKU-0002"),
        env.get_order("ORD-1003"),
        env.list_orders("C-07"),
        F.timeout("get_stock"),
        F.malformed("sku", "42", "SKU-NNNN"),
    ]
    texts = [fmt(s)["content"][0]["text"] for s in samples]
    return sum(len(t) for t in texts) / len(texts)


def estimate(tasks: list[dict[str, Any]], model: str = DEV_MODEL) -> dict[str, list[RunEstimate]]:
    per_arm: dict[str, list[RunEstimate]] = {}
    for arm, make_spec in ARMS.items():
        fmt = naive.format_outcome if arm == "naive" else pattern.format_outcome
        result_chars = sample_result_chars(fmt)
        ests = []
        for task in tasks:
            spec, _ = make_spec(task, model, MAX_TURNS, BUDGET_PER_RUN)
            base = len(spec.system_prompt) + tool_schema_chars(spec.tools) + len(task["prompt"])
            ests.append(estimate_run(base, result_chars, expected_model_turns(task)))
        per_arm[arm] = ests
    return per_arm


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
    per_arm = estimate(tasks, model)
    planned = sum(e.cost(model) for ests in per_arm.values() for e in ests) * runs_per_task
    if planned > ASK_ABOVE_USD and not allow_over_2:
        raise ledger.CapExceeded(f"estimated ${planned:.2f} > ${ASK_ABOVE_USD}: ask first")
    ledger.check_cap(ledger_path, planned_usd=planned, max_spend_usd=max_spend)
    commit = git_commit()  # before the run writes ledger.csv
    env = load_live_env()
    sweep = f"{STUDY}-{name}-{uuid.uuid4().hex[:6]}"
    done: list[RunMetrics] = []
    guard = SpendGuard(max_spend, planned_runs=len(tasks) * len(ARMS) * runs_per_task)
    try:
        asyncio.run(
            run_eval(
                tasks,
                ARMS,
                grade,
                model=model,
                runs_per_task=runs_per_task,
                max_turns=MAX_TURNS,
                budget_per_run=BUDGET_PER_RUN,
                env=env,
                trace_dir=REPO_ROOT / "runs" / sweep,
                on_run=done.append,
                guard=guard,
            )
        )
    finally:
        if done:
            ledger.append_row(
                ledger_path,
                ledger.LedgerRow(
                    script=SCRIPT,
                    model=model,
                    calls=len(done),
                    input_tokens=sum(r.input_tokens for r in done),
                    output_tokens=sum(r.output_tokens for r in done),
                    cache_read_tokens=sum(r.cache_read_tokens for r in done),
                    cache_write_tokens=sum(r.cache_write_tokens for r in done),
                    cost_usd=sum(r.cost_usd for r in done),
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
    return write_results(doc, done, results_dir, name)


def plan_text(model: str, runs_per_task: int, task_ids: list[str] | None) -> str:
    tasks = [t for t in load_tasks(TASKS_PATH) if not task_ids or t["id"] in task_ids]
    n = len(tasks) * runs_per_task
    return (
        f"P1 plan: {len(tasks)} tasks x {runs_per_task} runs x {len(ARMS)} arms on {model}, "
        f"max_turns={MAX_TURNS}, max_budget_usd={BUDGET_PER_RUN} per run.\n"
        f"Estimated cost of the first 5 runs per arm (character-based, see estimate.py):\n"
        + estimate_table(estimate(tasks, model), 5)
        + f"\nPlanned runs per arm: {n}. Dry run only; pass --live to spend money."
    )
