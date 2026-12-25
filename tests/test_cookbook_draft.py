"""Offline check of the cookbook notebook draft: run its definition cells (not the live task
loop) and exercise the fake tools and both formatters."""

import json
from pathlib import Path

NB = Path(__file__).parents[1] / "docs" / "cookbook" / "tool_errors_agents_can_recover_from.ipynb"


def test_notebook_draft_definitions_work(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "offline-check")
    cells = [c for c in json.loads(NB.read_text())["cells"] if c["cell_type"] == "code"]
    assert all(c["outputs"] == [] for c in cells)  # draft: not executed, no invented outputs
    g: dict = {}
    for c in cells[1:-1]:  # skip %pip and the live task loop
        exec("".join(c["source"]), g)
    plan = g["FaultPlan"]({"get_stock": {1: "timeout"}})
    try:
        g["get_stock"](plan, "SKU-0002")
    except g["ToolFault"] as fault:
        assert g["naive_format"](fault)["content"][0]["text"] == "Error: TimeoutError: timed out"
        assert json.loads(g["structured_format"](fault)["content"][0]["text"])["retryable"]
    assert g["get_stock"](plan, "SKU-0042")["stock"] == 55
    page = json.loads(
        g["structured_format"](g["list_orders"](g["FaultPlan"](), "C-07"))["content"][0]["text"]
    )
    assert page["partial"] and "cursor='p2'" in page["what_to_change"]
    # reviewer finding: no total and no remaining count, which would answer "how many orders?"
    assert "total" not in page and not any(ch.isdigit() for ch in page["what_to_change"][:-6])
