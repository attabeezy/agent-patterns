"""Check P2 v2 tasks before any arm runs. Labels are hand-written from extract.RULES; the
validator is only checked not to reject a correct record (it must never push a right answer
to a wrong one), not used to define labels."""

import json
from pathlib import Path

import pytest
from p2v2_structured_output.extract import SYSTEM_PROMPT, schema_valid
from p2v2_structured_output.schema import FIELDS
from p2v2_structured_output.store import ORDERS
from p2v2_structured_output.validator import blocking_problems

TASKS = [
    json.loads(x) for x in (Path(__file__).parents[1] / "tasks.jsonl").read_text().splitlines()
]


def test_shape():
    assert len(TASKS) == 16 and len({t["id"] for t in TASKS}) == 16
    for t in TASKS:
        assert sorted(t["expected"]) == sorted(FIELDS)
        assert t["label_reason"]


@pytest.mark.parametrize("task", TASKS, ids=lambda t: t["id"])
def test_expected_is_schema_valid_and_not_rejected_by_validator(task):
    assert schema_valid(dict(task["expected"], clarification_reason=None))
    assert blocking_problems(task["expected"], task["email"]) == []


def test_every_arm_sees_all_order_records():
    for oid, (cust, item, _, _) in ORDERS.items():
        assert oid in SYSTEM_PROMPT and cust in SYSTEM_PROMPT and item in SYSTEM_PROMPT


def test_some_labels_are_outside_what_the_validator_checks():
    # v15 (unsettled action) needs clarification but the validator finds nothing; v08 (no
    # customer id) does not. Labels follow the written rules, not the validator.
    from p2v2_structured_output.validator import problems

    by_id = {t["id"]: t for t in TASKS}
    assert by_id["v15"]["expected"]["needs_clarification"] and not problems(
        by_id["v15"]["expected"], by_id["v15"]["email"]
    )
