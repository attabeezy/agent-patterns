"""Check P2 tasks against the schema and the validator, before any arm exists."""

import json
from pathlib import Path

import pytest
from p2_structured_output.schema import FIELDS, SCHEMA
from p2_structured_output.validator import blocking_problems, problems

TASKS = [
    json.loads(x) for x in (Path(__file__).parents[1] / "tasks.jsonl").read_text().splitlines()
]


def test_shape():
    assert len(TASKS) >= 15 and len({t["id"] for t in TASKS}) == len(TASKS)
    assert {k for t in TASKS for k in t["fault_kinds"]} == {
        "clean",
        "missing",
        "contradictory",
        "out_of_range",
    }
    for t in TASKS:
        assert sorted(t["expected"]) == sorted(FIELDS)
        assert t["expected"]["action"] in SCHEMA["properties"]["action"]["enum"]


@pytest.mark.parametrize("task", TASKS, ids=lambda t: t["id"])
def test_expected_records_pass_the_validator(task):
    assert blocking_problems(task["expected"], task["email"]) == []
    # clarification is set exactly when the validator finds something to clarify
    assert task["expected"]["needs_clarification"] == bool(
        problems(task["expected"], task["email"])
    )


def test_validator_catches_invented_and_out_of_range_values():
    email = TASKS[3]["email"]  # s04: no order id in the text
    invented = dict(TASKS[3]["expected"], order_id="ORD-3002")
    assert any("does not appear" in p for p in blocking_problems(invented, email))
    s10 = TASKS[9]
    unflagged = dict(s10["expected"], needs_clarification=False)
    assert any("outside 1..2" in p for p in blocking_problems(unflagged, s10["email"]))
