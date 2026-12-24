"""Shared prompt, parsing and grading for the three P2 v2 arms. The system prompt, including
the labelling rules and every order record, is identical for all arms."""

from __future__ import annotations

import json
import re
from typing import Any

import jsonschema

from .schema import FIELDS, SCHEMA
from .store import orders_text

MAX_TOKENS = 4000  # Haiku 5.5 thinks by default; leave room so the JSON is not truncated

RULES = (
    "Extract the order change request from a customer email into a JSON object with the fields "
    "customer_id, order_id, action (refund, exchange, cancel, address_change or unknown), "
    "quantity, refund_amount, new_address, needs_clarification and clarification_reason.\n"
    "Rules:\n"
    "1. Fill a field only with a value the email states. Use null otherwise. Do not fill ids, "
    "quantities or amounts from the order records.\n"
    "2. If the customer corrects themselves, extract the last request. If the email does not "
    "settle on one action, use action unknown.\n"
    "3. Set needs_clarification to true exactly when the request cannot be carried out as "
    "stated, using the email and the order records below: a field the action needs is missing "
    "(refund and exchange need order_id and quantity, cancel needs order_id, address_change "
    "needs order_id and new_address); the order does not exist or belongs to a different "
    "customer than the one stated; the quantity is more than the units in the order; the refund "
    "amount is more than the order total; the product named is not in the order; or the email "
    "does not settle on one action. Otherwise false. A missing customer id alone is not a "
    "reason, and neither is a question with no change request (action unknown).\n"
    "4. When needs_clarification is true, say why in clarification_reason; otherwise null."
)
SYSTEM_PROMPT = RULES + "\n\nOrder records (read-only):\n" + orders_text()


def parse_json(text: str) -> dict[str, Any] | None:
    """Parse the first JSON object in text, tolerating code fences. None if it fails."""
    text = re.sub(r"```(?:json)?", "", text)
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        value = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else None


def schema_valid(record: dict[str, Any] | None) -> bool:
    if record is None:
        return False
    try:
        jsonschema.validate(record, SCHEMA)
    except jsonschema.ValidationError:
        return False
    return True


def _norm(v: Any) -> Any:
    if isinstance(v, str):
        return re.sub(r"\s+", " ", v.strip().lower().rstrip("."))
    return v


def field_correct(got: Any, want: Any) -> bool:
    if want is None or got is None:
        return got is None and want is None
    if isinstance(want, bool) or isinstance(got, bool):
        return got is want
    if isinstance(want, int | float):
        try:
            return abs(float(got) - float(want)) <= 0.01
        except (TypeError, ValueError):
            return False
    return _norm(got) == _norm(want)


def grade_record(record: dict[str, Any] | None, expected: dict[str, Any]) -> dict[str, Any]:
    record = record or {}
    correct = {f: field_correct(record.get(f), expected[f]) for f in FIELDS}
    invented = [f for f in FIELDS if expected[f] is None and record.get(f) is not None]
    return {
        "fields_correct": sum(correct.values()),
        "wrong_fields": [f for f, ok in correct.items() if not ok],
        "invented_values": len(invented),
        "clarification_correct": correct["needs_clarification"],
    }
