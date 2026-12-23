"""P2 offline tests with a fake Messages API client. Reply texts are hand-written fixtures in
tests/fixtures/p2_replies.json; parsing, schema checks, the validator, the repair turn and
grading run for real."""

import asyncio
import json
from pathlib import Path

import pytest
from p2_structured_output import eval as p2

from agent_patterns import report
from agent_patterns.api_runner import FakeClient, create
from agent_patterns.evalloop import load_tasks

FIX = json.loads((Path(__file__).parent / "fixtures" / "p2_replies.json").read_text())
assert "FIXTURE" in FIX["_label"]
TASKS = {t["id"]: t for t in load_tasks(p2.TASKS_PATH)}
MODEL = "claude-haiku-5-5"


def run(arm, task_id, *replies):
    client = FakeClient([FIX[r] for r in replies])
    m = asyncio.run(p2.run_one(client, TASKS[task_id], arm, 0, MODEL))
    return m, client


def test_prompt_only_invented_order_id_is_counted():
    m, client = run("prompt_only", "s04", "s04_invented_order")
    assert not m.passed and m.counters["invented_values"] == 1
    assert "output_config" not in client.requests[0]


def test_prompt_only_missing_fields_is_schema_invalid():
    m, _ = run("prompt_only", "s04", "s04_missing_field")
    assert m.counters["schema_invalid"] == 1 and not m.passed


def test_structured_sends_schema_and_grades_clarification():
    m, client = run("structured", "s10", "s10_unflagged")
    assert client.requests[0]["output_config"]["format"]["type"] == "json_schema"
    assert not m.passed and m.counters["clarification_correct"] == 0


def test_validated_repairs_once_with_validator_problems():
    m, client = run("validated", "s10", "s10_unflagged", "s10_flagged")
    assert m.passed and m.counters["repairs"] == 1 and m.num_turns == 2
    second = client.requests[1]["messages"]
    assert [x["role"] for x in second] == ["user", "assistant", "user"]
    assert "outside 1..2" in second[2]["content"]


def test_validated_clean_record_needs_one_call():
    m, client = run("validated", "s01", "s01_clean")
    assert m.passed and m.num_turns == 1 and len(client.requests) == 1


def test_no_sampling_params_or_prefill():
    for arm in p2.ARMS:
        _, client = run(arm, "s01", "s01_clean")
        assert not {"temperature", "top_p", "top_k"} & set(client.requests[0])
    with pytest.raises(ValueError):
        asyncio.run(
            create(
                FakeClient(["{}"]),
                model=MODEL,
                max_tokens=10,
                temperature=0,
                messages=[{"role": "user", "content": "x"}],
            )
        )
    with pytest.raises(ValueError):
        asyncio.run(
            create(
                FakeClient(["{}"]),
                model=MODEL,
                max_tokens=10,
                messages=[{"role": "user", "content": "x"}, {"role": "assistant", "content": "{"}],
            )
        )


def test_eval_end_to_end_with_fake_client(tmp_path):
    client = FakeClient(
        [FIX["s10_unflagged"], FIX["s10_unflagged"], FIX["s10_unflagged"], FIX["s10_flagged"]]
    )
    runs = asyncio.run(p2.run_eval(client, [TASKS["s10"]], MODEL, 1))
    assert [(r.arm, r.passed) for r in runs] == [
        ("prompt_only", False),
        ("structured", False),
        ("validated", True),
    ]
    doc = p2.build_results(
        study=p2.STUDY,
        script=p2.SCRIPT,
        runs=runs,
        arms=list(p2.ARMS),
        n_tasks=1,
        n_runs_per_task=1,
        date="2026-12-23",
    )
    p2.write_results(doc, runs, tmp_path, "fixture-check")
    table = report.render_study(p2.STUDY, report.latest_result(p2.STUDY, tmp_path))
    assert "| validated | claude-haiku-5-5 | 2026-12-23 | 1 | 1 of 1 (100%) |" in table


def test_plan_text_offline():
    assert "16 tasks x 3 runs x 3 arms" in p2.plan_text(MODEL, 3, None)
