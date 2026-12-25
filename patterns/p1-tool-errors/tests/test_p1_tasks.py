"""Check tasks.jsonl against the store. Written with the tasks, before pattern.py existed."""

import json
from pathlib import Path

import pytest
from p1_tool_errors import faults as F
from p1_tool_errors.store import connect
from p1_tool_errors.tools import ToolEnv

TASKS = [
    json.loads(x) for x in (Path(__file__).parents[1] / "tasks.jsonl").read_text().splitlines()
]
BY_ID = {t["id"]: t for t in TASKS}


def one(sql, *args):
    return connect().execute(sql, args).fetchone()[0]


def needles(task):
    e = task["expect"]
    return e.get("all_of", []) + e.get("any_of", [])


def test_task_count_and_ids():
    assert len(TASKS) >= 15
    assert len(BY_ID) == len(TASKS)
    kinds = {k for t in TASKS for k in t["fault_kinds"]}
    assert kinds == {
        "timeout",
        "rate_limit",
        "malformed_input",
        "empty_result",
        "partial_result",
        "not_found",
    }


@pytest.mark.parametrize(
    "task_id,sql,args",
    [
        ("t01", "SELECT stock FROM products WHERE sku=?", ("SKU-0002",)),
        ("t02", "SELECT stock FROM products WHERE sku=?", ("SKU-0004",)),
        ("t03", "SELECT status FROM orders WHERE order_id=?", ("ORD-1003",)),
        ("t04", "SELECT stock FROM products WHERE sku=?", ("SKU-0100",)),
        ("t05", "SELECT stock FROM products WHERE sku=?", ("SKU-0042",)),
        ("t06", "SELECT stock FROM products WHERE sku=?", ("SKU-0010",)),
        ("t07", "SELECT status FROM orders WHERE order_id=?", ("ORD-1006",)),
        ("t08", "SELECT printf('%.2f', price) FROM products WHERE name=?", ("Widget Pro II",)),
        ("t09", "SELECT printf('%.2f', price) FROM products WHERE name=?", ("Mug Enamel",)),
        ("t10", "SELECT stock FROM products WHERE name=?", ("Desk Lamp Arc",)),
        ("t11", "SELECT count(*) FROM orders WHERE customer_id=?", ("C-07",)),
        ("t12", "SELECT max(order_id) FROM orders WHERE customer_id=?", ("C-07",)),
        ("t13", "SELECT sum(qty) FROM orders WHERE customer_id=? AND sku='SKU-0005'", ("C-07",)),
        (
            "t14",
            "SELECT group_concat(order_id) FROM orders WHERE customer_id=? AND status='processing'",
            ("C-05",),
        ),
        ("t16", "SELECT sum(qty) FROM orders WHERE customer_id=? AND sku='SKU-0011'", ("C-05",)),
    ],
)
def test_expected_values_match_store(task_id, sql, args):
    value = str(one(sql, *args))
    assert value in needles(BY_ID[task_id]), (task_id, value)


def test_not_found_tasks_really_missing():
    assert one("SELECT count(*) FROM orders WHERE order_id='ORD-9999'") == 0
    assert one("SELECT count(*) FROM products WHERE sku='SKU-0999'") == 0
    assert one("SELECT stock FROM products WHERE sku='SKU-0043'") == 0  # t17: out of stock


def test_partial_tasks_need_more_than_one_page():
    env = ToolEnv()
    for cid in ("C-07", "C-05"):
        first = env.list_orders(cid)
        assert first.partial and first.next_cursor == "p2"
    assert env.list_orders("C-07", "p3").next_cursor is None


def test_empty_result_tasks_return_empty_on_the_literal_query():
    env = ToolEnv()
    assert env.search_products("Widget Pro 2").empty
    assert env.search_products("enamel mug").empty
    assert not env.search_products("enamel").empty


def test_malformed_tasks_raise_on_the_user_form():
    env = ToolEnv()
    for call in (
        lambda: env.get_stock("42"),
        lambda: env.get_stock("sku-0010"),
        lambda: env.get_order("1006"),
        lambda: env.get_stock("43"),
    ):
        with pytest.raises(F.ToolFault) as exc:
            call()
        assert exc.value.kind == "malformed_input"


def test_fault_plan_is_deterministic():
    plan = F.FaultPlan.from_task(BY_ID["t02"]["faults"])
    env = ToolEnv(plan=plan)
    for _ in range(2):
        with pytest.raises(F.ToolFault) as exc:
            env.get_stock("SKU-0004")
        assert exc.value.kind == "timeout"
    assert env.get_stock("SKU-0004").data["stock"] == 12
    with pytest.raises(ValueError):
        F.FaultPlan.from_task([{"tool": "get_stock", "fault": "explode", "on_calls": [1]}])


def test_format_hints_do_not_leak_task_answers():
    """Found in the first live probe: the sku hint said 'e.g. SKU-0042', which is t05's answer."""
    env = ToolEnv()
    hints = []
    for call in (
        lambda: env.get_stock("42"),
        lambda: env.get_order("1"),
        lambda: env.list_orders("7"),
    ):
        with pytest.raises(F.ToolFault) as exc:
            call()
        hints.append(exc.value.what_to_change)
    ids = {"SKU-0042", "SKU-0010", "SKU-0043", "ORD-1006", "C-07", "C-05"}
    assert not any(i in h for h in hints for i in ids)


def test_pattern_payloads_leak_only_the_known_total():
    """Reviewer finding (2026-12-24): the pattern arm's list_orders payload carries ``total``,
    which is t11's answer on the first page; the naive payload does not. Measured impact was
    zero (naive passed t11 in every run), and the sweeps are not rerun. This test lists every
    task whose answer appears in a first-page pattern payload but not in the naive one, so a
    new leak fails here."""
    import re

    from p1_tool_errors import naive, pattern

    leaks = set()
    for t in TASKS:
        for cust in set(re.findall(r"C-\d{2}", t["prompt"])):
            try:
                out = ToolEnv().list_orders(cust)
            except F.ToolFault:
                continue
            p_text = json.dumps(pattern.format_outcome(out))
            n_text = json.dumps(naive.format_outcome(out))
            for n in needles(t):
                if re.search(rf"\b{re.escape(n)}\b", p_text) and not re.search(
                    rf"\b{re.escape(n)}\b", n_text
                ):
                    leaks.add(t["id"])
    assert leaks == {"t11"}


def test_repeats_after_non_retryable(tmp_path):
    from p1_tool_errors.repeats import repeats_after_non_retryable

    rows = [
        {"type": "tool_call", "tool_name": "get_stock", "args_sha256": "a", "tool_use_id": "1"},
        {"type": "tool_result", "tool_use_id": "1", "is_error": True, "content": "KeyError: '42'"},
        {"type": "tool_call", "tool_name": "get_stock", "args_sha256": "a", "tool_use_id": "2"},
        {"type": "tool_call", "tool_name": "get_order", "args_sha256": "b", "tool_use_id": "3"},
        {"type": "tool_result", "tool_use_id": "3", "is_error": True, "content": "TimeoutError"},
        {"type": "tool_call", "tool_name": "get_order", "args_sha256": "b", "tool_use_id": "4"},
    ]
    f = tmp_path / "t01-naive-0.jsonl"
    f.write_text("\n".join(json.dumps(r) for r in rows))
    assert repeats_after_non_retryable(f) == 1  # the KeyError repeat; the timeout retry is fine
