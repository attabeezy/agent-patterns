"""P1 offline tests. Model turns come from hand-written fixtures in tests/fixtures/; tools,
faults, formatters, grading and result writing run for real. No network, no API key."""

import asyncio
import json
from pathlib import Path

import pytest
from p1_tool_errors import eval as p1
from p1_tool_errors import faults as F
from p1_tool_errors import naive, pattern
from p1_tool_errors.tools import ToolEnv

from agent_patterns import ledger, report
from agent_patterns.evalloop import load_tasks, run_eval
from agent_patterns.metrics import tool_calls
from agent_patterns.replay import load_fixture, scripted_stream
from agent_patterns.runner import run_task

FIX = Path(__file__).parent / "fixtures"
TASKS = {t["id"]: t for t in load_tasks(p1.TASKS_PATH)}


def run_fixture(task_id, arm, fixture):
    task = TASKS[task_id]
    spec, env = p1.ARMS[arm](task, "claude-haiku-5-5", 12, 0.05)
    stream = scripted_stream(load_fixture(FIX / fixture))
    rec = asyncio.run(run_task(task["prompt"], spec, task_id=task_id, run_id="r", stream=stream))
    return task, rec, spec, env


def results_text(rec, spec):
    return [c.result_text for c in tool_calls(rec.messages, f"mcp__{spec.server_name}__")]


def test_naive_shows_raw_exception_text():
    out = naive.format_outcome(F.malformed("sku", "42", "SKU-NNNN"))
    assert out == {"content": [{"type": "text", "text": "Error: KeyError: '42'"}], "is_error": True}


def test_pattern_shows_cause_retryable_and_change():
    body = json.loads(pattern.format_outcome(F.not_found("sku", "SKU-0999"))["content"][0]["text"])
    assert body["retryable"] is False and "do not retry" in body["what_to_change"]
    body = json.loads(pattern.format_outcome(F.timeout("get_stock"))["content"][0]["text"])
    assert body["retryable"] is True and body["error"] == "timeout"


def test_pattern_marks_partial_and_empty_results():
    env = ToolEnv()
    page = json.loads(pattern.format_outcome(env.list_orders("C-07"))["content"][0]["text"])
    assert page["partial"] and page["total"] == 13 and "8 more orders" in page["what_to_change"]
    last = json.loads(pattern.format_outcome(env.list_orders("C-07", "p3"))["content"][0]["text"])
    assert last["partial"] is False and len(last["items"]) == 3
    empty = json.loads(
        pattern.format_outcome(env.search_products("enamel mug"))["content"][0]["text"]
    )
    assert empty["empty"] and "'enamel'" in empty["what_to_change"]


def test_t01_pattern_fixture_recovers_from_timeout():
    task, rec, spec, env = run_fixture("t01", "pattern", "t01_pattern_retries.json")
    texts = results_text(rec, spec)
    assert '"retryable": true' in texts[0] and '"stock": 37' in texts[1]
    passed, detail, counters = p1.grade(task, rec, spec, env)
    assert passed and counters == {"repeated_failing_calls": 0, "tool_calls": 2, "tool_errors": 1}


def test_t01_naive_fixture_gives_up():
    task, rec, spec, env = run_fixture("t01", "naive", "t01_naive_gives_up.json")
    assert results_text(rec, spec) == ["Error: TimeoutError: timed out"]
    passed, detail, _ = p1.grade(task, rec, spec, env)
    assert not passed and "missing '37'" in detail


def test_t05_naive_fixture_repeats_failing_call():
    task, rec, spec, env = run_fixture("t05", "naive", "t05_naive_repeats.json")
    passed, _, counters = p1.grade(task, rec, spec, env)
    assert not passed and counters["repeated_failing_calls"] == 1


def test_t05_pattern_fixture_fixes_input():
    task, rec, spec, env = run_fixture("t05", "pattern", "t05_pattern_fixes_input.json")
    assert "SKU-NNNN" in results_text(rec, spec)[0]
    assert p1.grade(task, rec, spec, env)[0]


def test_t11_fixtures_partial_results():
    task, rec, spec, env = run_fixture("t11", "naive", "t11_naive_first_page_only.json")
    assert '"next_cursor": "p2"' in results_text(rec, spec)[0]
    assert not p1.grade(task, rec, spec, env)[0]
    task, rec, spec, env = run_fixture("t11", "pattern", "t11_pattern_pages.json")
    assert p1.grade(task, rec, spec, env)[0]


def test_eval_loop_end_to_end_with_fixtures(tmp_path):
    """Full path from tasks to a rendered table, on fixtures. Written to tmp, never results/."""
    pairs = {
        ("t01", "naive"): "t01_naive_gives_up.json",
        ("t01", "pattern"): "t01_pattern_retries.json",
        ("t05", "naive"): "t05_naive_repeats.json",
        ("t05", "pattern"): "t05_pattern_fixes_input.json",
    }
    tasks = [TASKS["t01"], TASKS["t05"]]

    def stream_for(task, arm, rep):
        return scripted_stream(load_fixture(FIX / pairs[(task["id"], arm)]))

    runs = asyncio.run(
        run_eval(
            tasks,
            p1.ARMS,
            p1.grade,
            model="claude-haiku-5-5",
            runs_per_task=1,
            max_turns=12,
            budget_per_run=0.05,
            stream_for=stream_for,
            trace_dir=tmp_path / "runs",
        )
    )
    assert [(r.task_id, r.arm, r.passed) for r in runs] == [
        ("t01", "naive", False),
        ("t01", "pattern", True),
        ("t05", "naive", False),
        ("t05", "pattern", True),
    ]
    trace = (tmp_path / "runs" / "t05-naive-0.jsonl").read_text().splitlines()
    assert json.loads(trace[0])["type"] == "run_start" and json.loads(trace[-1])["type"] == "grade"
    doc = p1.build_results(
        study=p1.STUDY,
        script=p1.SCRIPT,
        runs=runs,
        arms=list(p1.ARMS),
        n_tasks=2,
        n_runs_per_task=1,
        date="2026-12-23",
    )
    p1.write_results(doc, runs, tmp_path / "results", "fixture-check")
    table = report.render_study(p1.STUDY, report.latest_result(p1.STUDY, tmp_path / "results"))
    assert "| naive | claude-haiku-5-5 | 2026-12-23 | 2 | 0 of 2 (0%) |" in table
    assert "| pattern | claude-haiku-5-5 | 2026-12-23 | 2 | 2 of 2 (100%) |" in table


def test_plan_text_is_offline_and_has_estimate():
    text = p1.plan_text("claude-haiku-5-5", 3, None)
    assert "18 tasks x 3 runs x 2 arms" in text and "claude-sonnet-5-5, 5 runs" in text


def test_run_live_refuses_at_cap_before_loading_key(tmp_path, monkeypatch):
    path = tmp_path / "ledger.csv"
    ledger.append_row(path, ledger.LedgerRow("x", "claude-haiku-5-5", 1, 0, 0, 0, 0, 4.0))

    def no_env(*a, **k):
        raise AssertionError("key loaded")

    monkeypatch.setattr(p1, "load_live_env", no_env)
    with pytest.raises(ledger.CapExceeded):
        p1.run_live(
            model="claude-haiku-5-5",
            runs_per_task=1,
            task_ids=["t01"],
            name="x",
            results_dir=tmp_path,
            ledger_path=path,
        )
