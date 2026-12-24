"""P2 v2 offline tests with a fake client and labelled fixture replies."""

import asyncio
import json
from pathlib import Path

from p2v2_structured_output import eval as p2

from agent_patterns.api_runner import FakeClient
from agent_patterns.evalloop import load_tasks

FIX = json.loads((Path(__file__).parent / "fixtures" / "p2v2_replies.json").read_text())
assert "FIXTURE" in FIX["_label"]
TASKS = {t["id"]: t for t in load_tasks(p2.TASKS_PATH)}
MODEL = "claude-haiku-5-5"


def test_all_arms_get_the_same_system_prompt_with_order_records():
    systems = set()
    for arm in p2.ARMS:
        client = FakeClient([FIX["v01_clean"]])
        m = asyncio.run(p2.run_one(client, TASKS["v01"], arm, 0, MODEL))
        assert m.passed
        system = client.requests[0]["system"]
        systems.add(system.replace(" Reply with only the JSON object.", ""))
        assert "ORD-5008 | C-36 | Stapler Heavy | 2 | 42.00" in system
    assert len(systems) == 1


def test_validated_repairs_out_of_range_once():
    client = FakeClient([FIX["v09_unflagged"], FIX["v09_flagged"]])
    m = asyncio.run(p2.run_one(client, TASKS["v09"], "validated", 0, MODEL))
    assert m.passed and m.counters["repairs"] == 1
    assert "outside 1..3" in client.requests[1]["messages"][2]["content"]


def test_structured_unflagged_fails():
    client = FakeClient([FIX["v09_unflagged"]])
    m = asyncio.run(p2.run_one(client, TASKS["v09"], "structured", 0, MODEL))
    assert not m.passed and m.counters["clarification_correct"] == 0


def test_plan_text_offline():
    assert "16 tasks x 3 runs x 3 arms" in p2.plan_text(MODEL, 3, None)
