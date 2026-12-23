"""The four P1 tools over the fake store, shared by both arms.

Tool functions return an ``Outcome`` or raise ``ToolFault``. Each arm supplies a formatter
that turns outcomes and faults into the text the model reads. Tool names, descriptions and
schemas are identical across arms.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from claude_agent_sdk import SdkMcpTool, tool

from . import faults as F
from .store import connect

PAGE_SIZE = 5
SKU_RE, ORDER_RE, CUSTOMER_RE = r"SKU-\d{4}", r"ORD-\d{4}", r"C-\d{2}"


@dataclass
class Outcome:
    tool: str
    data: Any
    empty: bool = False
    empty_cause: str = ""  # "no_match" or "index_rebuilding"
    query: str = ""
    partial: bool = False
    total: int = 0
    next_cursor: str | None = None


@dataclass
class ToolEnv:
    plan: F.FaultPlan = field(default_factory=F.FaultPlan)
    log: list[dict[str, Any]] = field(default_factory=list)

    def __post_init__(self):
        self.db = connect()

    def search_products(self, query: str) -> Outcome:
        injected = self.plan.raise_if_scheduled("search_products")
        rows = self.db.execute(
            "SELECT sku, name, price FROM products WHERE lower(name) LIKE ? ORDER BY sku",
            (f"%{query.lower()}%",),
        ).fetchall()
        items = [dict(r) for r in rows]
        if injected == "empty_result":
            return Outcome("search_products", [], True, "index_rebuilding", query)
        return Outcome("search_products", items, not items, "no_match" if not items else "", query)

    def get_stock(self, sku: str) -> Outcome:
        self.plan.raise_if_scheduled("get_stock")
        if not re.fullmatch(SKU_RE, sku):
            raise F.malformed(
                "sku", sku, "SKU-NNNN with 4 digits and capital letters, e.g. SKU-0042"
            )
        row = self.db.execute(
            "SELECT sku, name, stock FROM products WHERE sku = ?", (sku,)
        ).fetchone()
        if row is None:
            raise F.not_found("sku", sku)
        return Outcome("get_stock", dict(row))

    def get_order(self, order_id: str) -> Outcome:
        self.plan.raise_if_scheduled("get_order")
        if not re.fullmatch(ORDER_RE, order_id):
            raise F.malformed("order_id", order_id, "ORD-NNNN with 4 digits, e.g. ORD-1001")
        row = self.db.execute("SELECT * FROM orders WHERE order_id = ?", (order_id,)).fetchone()
        if row is None:
            raise F.not_found("order_id", order_id)
        return Outcome("get_order", dict(row))

    def list_orders(self, customer_id: str, cursor: str | None = None) -> Outcome:
        self.plan.raise_if_scheduled("list_orders")
        if not re.fullmatch(CUSTOMER_RE, customer_id):
            raise F.malformed("customer_id", customer_id, "C-NN with 2 digits, e.g. C-07")
        page = 1
        if cursor:
            m = re.fullmatch(r"p(\d+)", cursor)
            if not m:
                raise F.malformed("cursor", cursor, "the next_cursor value from the previous page")
            page = int(m.group(1))
        rows = self.db.execute(
            "SELECT * FROM orders WHERE customer_id = ? ORDER BY order_id", (customer_id,)
        ).fetchall()
        if not rows:
            raise F.not_found("customer_id", customer_id)
        start = (page - 1) * PAGE_SIZE
        items = [dict(r) for r in rows[start : start + PAGE_SIZE]]
        more = start + PAGE_SIZE < len(rows)
        return Outcome(
            "list_orders",
            items,
            partial=more,
            total=len(rows),
            next_cursor=f"p{page + 1}" if more else None,
        )


Formatter = Callable[[Outcome | F.ToolFault], dict[str, Any]]


def text_result(payload: Any, is_error: bool = False) -> dict[str, Any]:
    text = payload if isinstance(payload, str) else json.dumps(payload, sort_keys=True)
    out: dict[str, Any] = {"content": [{"type": "text", "text": text}]}
    if is_error:
        out["is_error"] = True
    return out


def make_tools(env: ToolEnv, fmt: Formatter) -> list[SdkMcpTool[Any]]:
    def call(name: str, fn: Callable[[], Outcome], args: dict[str, Any]) -> dict[str, Any]:
        try:
            outcome: Outcome | F.ToolFault = fn()
        except F.ToolFault as fault:
            outcome = fault
        env.log.append({"tool": name, "args": args, "fault": getattr(outcome, "kind", None)})
        return fmt(outcome)

    @tool(
        "search_products", "Search products by name. Returns sku, name and price.", {"query": str}
    )
    async def search_products(args):
        return call("search_products", lambda: env.search_products(args["query"]), args)

    @tool("get_stock", "Get the units in stock for one product by sku.", {"sku": str})
    async def get_stock(args):
        return call("get_stock", lambda: env.get_stock(args["sku"]), args)

    @tool("get_order", "Get one order by order id.", {"order_id": str})
    async def get_order(args):
        return call("get_order", lambda: env.get_order(args["order_id"]), args)

    @tool(
        "list_orders",
        "List a customer's orders.",
        {
            "type": "object",
            "properties": {"customer_id": {"type": "string"}, "cursor": {"type": "string"}},
            "required": ["customer_id"],
        },
    )
    async def list_orders(args):
        return call(
            "list_orders", lambda: env.list_orders(args["customer_id"], args.get("cursor")), args
        )

    return [search_products, get_stock, get_order, list_orders]


SYSTEM_PROMPT = (
    "You are an inventory assistant for a small shop. Use the tools to answer the user's "
    "question. Give the specific number, price, status or order id they asked for in a short "
    "final answer. If the answer cannot be found, say so plainly."
)
SERVER_NAME = "shop"
