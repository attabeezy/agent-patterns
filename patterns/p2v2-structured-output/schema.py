"""The record extracted from a customer email, as a JSON Schema usable with structured outputs."""

from __future__ import annotations

ACTIONS = ["refund", "exchange", "cancel", "address_change", "unknown"]
FIELDS = [
    "customer_id",
    "order_id",
    "action",
    "quantity",
    "refund_amount",
    "new_address",
    "needs_clarification",
]
REQUIRED_BY_ACTION = {
    "refund": ["order_id", "quantity"],
    "exchange": ["order_id", "quantity"],
    "cancel": ["order_id"],
    "address_change": ["order_id", "new_address"],
    "unknown": [],
}

SCHEMA = {
    "type": "object",
    "properties": {
        "customer_id": {"type": ["string", "null"]},
        "order_id": {"type": ["string", "null"]},
        "action": {"type": "string", "enum": ACTIONS},
        "quantity": {"type": ["integer", "null"]},
        "refund_amount": {"type": ["number", "null"]},
        "new_address": {"type": ["string", "null"]},
        "needs_clarification": {"type": "boolean"},
        "clarification_reason": {"type": ["string", "null"]},
    },
    "required": FIELDS + ["clarification_reason"],
    "additionalProperties": False,
}
