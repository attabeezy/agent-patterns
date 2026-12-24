"""Semantic checks a schema cannot express. Used by the third arm for one repair attempt.

In v2 the order records are in every arm's prompt; the validator adds a check, not data.
Task labels are hand-written from the rules in extract.RULES, not derived from this module.

Rules (a violation is acceptable only if the record sets needs_clarification):
- order_id and customer_id must appear in the email text (otherwise they were invented);
- the order must exist and belong to the stated customer;
- quantity must be between 1 and the ordered quantity; refund_amount at most the order total;
- fields required by the action must be present;
- if the email names a product, the order must contain that product.
"""

from __future__ import annotations

from typing import Any

from .schema import REQUIRED_BY_ACTION
from .store import CATALOG_WORDS, ORDERS


def problems(record: dict[str, Any], email: str) -> list[str]:
    """All semantic problems, whether or not needs_clarification is set."""
    out: list[str] = []
    text = email.lower()
    for f in ("order_id", "customer_id"):
        v = record.get(f)
        if v is not None and str(v).lower() not in text:
            out.append(f"{f} {v!r} does not appear in the email; use null if it is not stated")
    order = ORDERS.get(record.get("order_id") or "")
    if record.get("order_id") and order is None:
        out.append(f"order {record['order_id']!r} does not exist")
    if order:
        cust, item, qty, total = order
        if record.get("customer_id") and record["customer_id"] != cust:
            out.append(f"order {record['order_id']} belongs to {cust}, not {record['customer_id']}")
        q = record.get("quantity")
        if q is not None and not 1 <= q <= qty:
            out.append(f"quantity {q} is outside 1..{qty} (units in {record['order_id']})")
        amt = record.get("refund_amount")
        if amt is not None and not 0 < amt <= total:
            out.append(f"refund_amount {amt} is outside 0..{total:.2f} (order total)")
        named = {w for w in CATALOG_WORDS if w in text}
        if named and not any(w in item.lower() for w in named):
            out.append(f"the email names {sorted(named)} but {record['order_id']} contains {item}")
    for f in REQUIRED_BY_ACTION.get(record.get("action", "unknown"), []):
        if record.get(f) in (None, ""):
            out.append(f"{f} is required for action {record.get('action')!r} but missing")
    return out


def blocking_problems(record: dict[str, Any], email: str) -> list[str]:
    """Problems that make the record wrong as returned: any problem without the clarification
    flag, and invented ids even with it."""
    ps = problems(record, email)
    invented = [p for p in ps if "does not appear in the email" in p]
    if record.get("needs_clarification"):
        return invented
    return ps + (["needs_clarification is false but problems were found"] if ps else [])
