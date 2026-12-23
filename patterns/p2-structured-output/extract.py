"""Shared prompt, parsing and grading for the three P2 arms."""

from __future__ import annotations

import json
import re
from typing import Any

import jsonschema

from .schema import FIELDS, SCHEMA

MAX_TOKENS = 4000  # Haiku 5.5 thinks by default; leave room so the JSON is not truncated

SYSTEM_PROMPT = (
    "Extract the order change request from a customer email into a JSON object with the fields "
    "customer_id, order_id, action (refund, exchange, cancel, address_change or unknown), "
    "quantity, refund_amount, new_address, needs_clarification and clarification_reason. "
    "Use null for anything the email does not state. Do not guess ids, quantities or amounts. "
    "Set needs_clarification to true when information the action needs is missing, "
    "contradictory or impossible, and say why in clarification_reason."
)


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
