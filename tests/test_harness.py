"""Harness tests. All offline: fake message streams and hand-written fixtures only."""

import asyncio
import json
from pathlib import Path

import pytest
from claude_agent_sdk import (
    AssistantMessage,
    HookMatcher,
    ResultMessage,
    TextBlock,
    ToolResultBlock,
    ToolUseBlock,
    UserMessage,
    tool,
)

from agent_patterns import graders, ledger, metrics, report, results
from agent_patterns.prices import chars_to_tokens, cost_usd
from agent_patterns.replay import load_fixture, scripted_stream
from agent_patterns.runner import AgentSpec, build_options, run_task
from agent_patterns.trace import TraceWriter, redact

FIXTURES = Path(__file__).parent / "fixtures"


@tool("echo", "Echo text back", {"text": str})
async def echo(args):
    return {"content": [{"type": "text", "text": args["text"]}]}


def spec(**kw):
    return AgentSpec(
        config_id="test", system_prompt="You echo.", server_name="t", tools=[echo], **kw
    )


def test_build_options_restricts_agent():
    opts = build_options(spec(), env={"ANTHROPIC_API_KEY": "x"})
    assert opts.model == "claude-haiku-5-5"
    assert opts.max_turns == 12 and opts.max_budget_usd == 0.05
    assert opts.system_prompt == "You echo."
    assert opts.tools == [] and opts.allowed_tools == ["mcp__t__echo"]
    assert opts.setting_sources == [] and opts.strict_mcp_config
    assert opts.permission_mode == "dontAsk"


def test_build_options_requires_limits():
    with pytest.raises(ValueError):
        build_options(spec(max_turns=None))


def test_run_task_with_fixture_executes_tools():
    fixture = load_fixture(FIXTURES / "harness_two_turns.json")
    rec = asyncio.run(
        run_task("say hi", spec(), task_id="t1", run_id="r1", stream=scripted_stream(fixture))
    )
    assert rec.error is None and rec.result.num_turns == 2
    calls = metrics.tool_calls(rec.messages, strip_prefix="mcp__t__")
    assert [(c.name, c.result_text, c.is_error) for c in calls] == [("echo", "hi", False)]
    assert rec.final_text() == "The tool said hi."
    # three assistant messages share msg ids across two turns; sum once per id
    assert metrics.sum_usage_by_message_id(rec.messages) == {
        "input_tokens": 120,
        "output_tokens": 15,
        "cache_read_tokens": 0,
        "cache_write_tokens": 0,
    }
    m = metrics.run_metrics(rec, arm="a", rep=0, passed=True)
    assert m.input_tokens == 120 and m.tokens_source == "result_message"


def test_unlabelled_fixture_rejected(tmp_path):
    p = tmp_path / "x.json"
    p.write_text(json.dumps({"turns": []}))
    with pytest.raises(ValueError):
        load_fixture(p)


def test_replay_runs_pre_tool_use_hook_deny():
    async def deny(inp, tool_use_id, ctx):
        return {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": "no",
            }
        }

    s = spec(hooks={"PreToolUse": [HookMatcher(matcher="mcp__t__echo", hooks=[deny])]})
    fixture = load_fixture(FIXTURES / "harness_two_turns.json")
    rec = asyncio.run(run_task("x", s, task_id="t", run_id="r", stream=scripted_stream(fixture)))
    calls = metrics.tool_calls(rec.messages, strip_prefix="mcp__t__")
    assert calls[0].is_error and calls[0].result_text == "PreToolUse:mcp__t__echo hook error: no"


def test_run_task_records_stream_error():
    async def boom(prompt, options, spec):
        yield AssistantMessage(content=[TextBlock("hi")], model="m", message_id="a")
        raise RuntimeError("connection lost")

    rec = asyncio.run(run_task("x", spec(), task_id="t", run_id="r", stream=boom))
    assert rec.error == "RuntimeError: connection lost" and rec.result is None
    m = metrics.run_metrics(rec, arm="a", rep=0, passed=False)
    assert m.is_error and m.tokens_source == "per_message_id"


def test_repeated_failing_calls():
    msgs = []
    for i, err in enumerate([True, True, False, True]):
        args = {"sku": "a"} if i < 3 else {"sku": "b"}
        msgs.append(AssistantMessage(content=[ToolUseBlock(f"u{i}", "get", args)], model="m"))
        msgs.append(UserMessage(content=[ToolResultBlock(f"u{i}", "x", is_error=err)]))
    assert metrics.repeated_failing_calls(metrics.tool_calls(msgs)) == 1


def test_aggregate_and_format_rate():
    def rm(passed, turns, cost, rfc):
        return metrics.RunMetrics(
            "t",
            "a",
            0,
            "m",
            passed,
            "success",
            False,
            turns,
            10,
            2,
            0,
            0,
            cost,
            100,
            120,
            "result_message",
            counters={"rfc": rfc},
        )

    agg = metrics.aggregate([rm(True, 3, 0.01, 0), rm(False, 5, 0.02, 2), rm(True, 4, 0.0, 1)])
    assert agg["passes"] == 2 and agg["median_turns"] == 4 and agg["counters"]["rfc"] == 3
    assert agg["cost_usd"] == 0.03
    assert metrics.format_rate(41, 45) == "41 of 45 (91%)"
    assert metrics.format_rate(0, 0) == "not run"


def test_graders():
    assert graders.contains("Stock is 1,250 units", "1250")
    assert not graders.contains("Stock is 125 units", "12")
    assert graders.contains("Out of STOCK", "out of stock")
    assert graders.contains("totaling **$129.00**", "129")  # sweep audit, P5 a04
    assert not graders.contains("about 129.50 total", "129")
    assert graders.contains("costs 14.99", "14.99") and not graders.contains("14.995", "14.99")
    ok, detail = graders.check_text("37 units", {"all_of": ["37"], "none_of": ["error"]})
    assert ok and detail == "ok"
    ok, detail = graders.check_text("x", {"any_of": ["a", "b"]})
    assert not ok


def test_redaction():
    text = "key sk-ant-abc123_X and me@example.com in /home/someone/proj ghp_" + "a" * 24
    out = redact(text, home="/home/someone")
    assert "sk-ant" not in out and "example.com" not in out and "/home/someone" not in out
    assert "[REDACTED:anthropic_key]" in out and "[REDACTED:github_token]" in out


def test_trace_writer(tmp_path):
    tw = TraceWriter("r1")
    tw.add({"type": "run_start", "prompt": "mail me@example.com"})
    tw.add_message(ResultMessage("success", 1, 1, False, 1, "s"))
    lines = [json.loads(x) for x in tw.write(tmp_path / "r.jsonl").read_text().splitlines()]
    assert [x["seq"] for x in lines] == [0, 1] and lines[1]["type"] == "result"
    assert "example.com" not in lines[0]["prompt"]


def test_ledger_and_cap(tmp_path):
    path = tmp_path / "ledger.csv"
    assert ledger.check_cap(path) == 0.0
    ledger.append_row(
        path, ledger.LedgerRow("s.py", "claude-haiku-5-5", 5, 1000, 200, 0, 0, 1.5, note="a,b")
    )
    ledger.append_row(path, ledger.LedgerRow("s.py", "claude-haiku-5-5", 5, 1000, 200, 0, 0, 2.0))
    lines = path.read_text().splitlines()
    assert lines[0] == ",".join(ledger.HEADER) and len(lines) == 3 and "a;b" in lines[1]
    assert ledger.total_spend(path) == pytest.approx(3.5)
    with pytest.raises(ledger.CapExceeded):
        ledger.check_cap(path, planned_usd=0.6)
    ledger.append_row(path, ledger.LedgerRow("s.py", "m", 1, 0, 0, 0, 0, 0.5))
    with pytest.raises(ledger.CapExceeded):
        ledger.check_cap(path)
    with pytest.raises(ValueError):
        ledger.LedgerRow("s", "m", 1, 0, 0, 0, 0, 0.0, cost_source="guess").to_csv_dict()


def test_project_ledger_is_header_only_or_valid():
    path = Path(__file__).parents[1] / "ledger.csv"
    assert path.read_text().splitlines()[0] == ",".join(ledger.HEADER)


def test_prices():
    assert cost_usd("claude-haiku-5-5", 1_000_000, 1_000_000) == pytest.approx(0.60)
    assert cost_usd(
        "claude-sonnet-5-5", 1_000_000, 0, cache_read_tokens=1_000_000
    ) == pytest.approx(2.1)  # Sonnet 5.5 cache reads $0.10 per MTok
    assert cost_usd("claude-haiku-5-5", 0, 0, cache_read_tokens=1_000_000) == pytest.approx(0.01)
    assert chars_to_tokens("abcde") == 2


def test_price_table_reproduces_cli_cost_per_model():
    """Sonnet entry from a live trace (results/p1-tool-errors, t01-naive-0, 2026-12-24)."""
    assert cost_usd("claude-sonnet-5-5", 6, 160, 2574, 1485) == pytest.approx(0.0055819)


def test_report_not_run_when_empty(tmp_path):
    out = report.render_all(tmp_path)
    assert "P1." in out and "P5." in out
    body = [
        line
        for line in out.splitlines()
        if line.startswith("| naive") or line.startswith("| pattern")
    ]
    assert body and all(line.count("not run") >= 6 for line in body)


def test_results_roundtrip(tmp_path):
    runs = [
        metrics.RunMetrics(
            "t1",
            arm,
            0,
            "claude-haiku-5-5",
            arm == "pattern",
            "success",
            False,
            3,
            10,
            2,
            0,
            0,
            0.001,
            100,
            110,
            "result_message",
            counters={"repeated_failing_calls": int(arm == "naive")},
        )
        for arm in ("naive", "pattern")
    ]
    doc = results.build_results(
        study="p1-tool-errors",
        script="x.py",
        runs=runs,
        arms=["naive", "pattern"],
        n_tasks=1,
        n_runs_per_task=1,
        date="2026-12-23",
    )
    path = results.write_results(doc, runs, tmp_path, "unit")
    assert path.name == "2026-12-23-unit.json"
    assert (tmp_path / "p1-tool-errors" / "raw" / "2026-12-23-unit.jsonl").exists()
    table = report.render_study("p1-tool-errors", report.latest_result("p1-tool-errors", tmp_path))
    assert "0 of 1 (0%)" in table and "1 of 1 (100%)" in table and "claude-haiku-5-5" in table


def test_probe_results_are_not_headline(tmp_path):
    runs = [
        metrics.RunMetrics(
            "t1",
            "naive",
            0,
            "claude-haiku-5-5",
            True,
            "success",
            False,
            3,
            10,
            2,
            0,
            0,
            0.001,
            100,
            110,
            "result_message",
        )
    ]
    doc = results.build_results(
        study="p1-tool-errors",
        script="x.py",
        runs=runs,
        arms=["naive"],
        n_tasks=1,
        n_runs_per_task=1,
        date="2026-12-23",
        probe=True,
    )
    results.write_results(doc, runs, tmp_path, "probe")
    assert report.latest_result("p1-tool-errors", tmp_path) is None
    probe = report.latest_result("p1-tool-errors", tmp_path, include_probes=True)
    assert "PROBE" in report.render_study("p1-tool-errors", probe)


def test_tokens_prefer_model_usage():
    """Shape taken from a live ResultMessage (numbers from t01-naive probe, 2026-12-23)."""
    from agent_patterns.runner import RunRecord

    res = ResultMessage(
        "success",
        3953,
        3000,
        False,
        2,
        "s",
        total_cost_usd=0.000372215,
        usage={
            "input_tokens": 4,
            "output_tokens": 101,
            "cache_read_input_tokens": 1249,
            "cache_creation_input_tokens": 1389,
        },
        model_usage={
            "claude-haiku-5-5": {
                "inputTokens": 1226,
                "outputTokens": 127,
                "cacheReadInputTokens": 1249,
                "cacheCreationInputTokens": 1389,
            }
        },
    )
    m = metrics.run_metrics(
        RunRecord("r", "t", "c", "claude-haiku-5-5", [res], res), arm="a", rep=0, passed=True
    )
    assert (m.input_tokens, m.output_tokens, m.tokens_source) == (1226, 127, "model_usage")
    priced = cost_usd("claude-haiku-5-5", 1226, 127, 1249, 1389)
    assert priced == pytest.approx(res.total_cost_usd, rel=1e-6)


def test_spend_guard_stops_before_crossing_limit():
    from agent_patterns.evalloop import SpendGuard, SpendStop

    g = SpendGuard(0.01)
    g.check()
    for _ in range(3):
        g.add(0.002)
    g.check()  # 0.006 + 2 * 0.002 = 0.010, not above the limit
    g.add(0.002)  # 0.008 + 0.004 = 0.012 > 0.010
    with pytest.raises(SpendStop):
        g.check()
    assert g.stopped
    SpendGuard(None).check()


def test_frozen_marker(tmp_path):
    import hashlib

    from agent_patterns.evalloop import frozen

    tasks = tmp_path / "tasks.jsonl"
    tasks.write_text('{"id": "x"}\n')
    assert not frozen(tasks)
    sha = hashlib.sha256(tasks.read_bytes()).hexdigest()
    (tmp_path / "FROZEN").write_text(json.dumps({"date": "2026-12-23", "tasks_sha256": sha}))
    assert frozen(tasks)
    tasks.write_text('{"id": "y"}\n')
    with pytest.raises(RuntimeError):
        frozen(tasks)


def test_regrade_only_touches_text_failures():
    from agent_patterns.regrade import text_only_failure

    assert text_only_failure("missing '129'")
    assert text_only_failure("forbidden 'ORD-1201'; forbidden 'ORD-1205'")
    assert not text_only_failure("missing effects [...]")
    assert not text_only_failure("no result: RuntimeError")
    assert not text_only_failure("")


def test_spend_guard_aborts_on_projection():
    from agent_patterns.evalloop import SpendGuard, SpendStop

    g = SpendGuard(1.0, planned_runs=100, check_after=5)
    for _ in range(5):
        g.check()
        g.add(0.02)  # projects 2.00 for 100 runs
    with pytest.raises(SpendStop):
        g.check()
    assert "project $2.00" in g.reason
    ok = SpendGuard(1.0, planned_runs=100, check_after=5)
    for _ in range(6):
        ok.check()
        ok.add(0.005)
    assert ok.projection == pytest.approx(0.5)


def test_report_shows_one_row_per_model(tmp_path):
    for model, date in (("claude-haiku-5-5", "2026-12-23"), ("claude-sonnet-5-5", "2026-12-24")):
        runs = [
            metrics.RunMetrics(
                "t1",
                arm,
                0,
                model,
                True,
                "success",
                False,
                2,
                1,
                1,
                0,
                0,
                0.01,
                10,
                10,
                "model_usage",
            )
            for arm in ("naive", "pattern")
        ]
        doc = results.build_results(
            study="p1-tool-errors",
            script="x",
            runs=runs,
            arms=["naive", "pattern"],
            n_tasks=1,
            n_runs_per_task=1,
            date=date,
        )
        results.write_results(doc, runs, tmp_path, f"sweep-{model}")
    out = report.render_study("p1-tool-errors", report.latest_results("p1-tool-errors", tmp_path))
    rows = [x for x in out.splitlines() if x.startswith("| naive")]
    assert len(rows) == 2 and "haiku" in rows[0] and "sonnet" in rows[1]


def test_check_cap_uses_hard_stop_when_set(tmp_path):
    path = tmp_path / "ledger.csv"
    ledger.append_row(path, ledger.LedgerRow("s.py", "m", 1, 0, 0, 0, 0, 1.0649))
    # no hard stop: the estimate is the plan, and 1.0649 + 2.94 > 4.00 is refused
    with pytest.raises(ledger.CapExceeded):
        ledger.check_cap(path, planned_usd=2.94)
    # hard stop 1.60 bounds the sweep: 1.0649 + 1.60 <= 4.00 passes
    assert ledger.check_cap(path, planned_usd=2.94, max_spend_usd=1.60) == pytest.approx(1.0649)
    # hard stop that would cross the cap is still refused
    with pytest.raises(ledger.CapExceeded):
        ledger.check_cap(path, planned_usd=5.0, max_spend_usd=3.0)
    # an estimate below the hard stop is used as is
    with pytest.raises(ledger.CapExceeded):
        ledger.check_cap(path, planned_usd=3.0, max_spend_usd=3.5)
