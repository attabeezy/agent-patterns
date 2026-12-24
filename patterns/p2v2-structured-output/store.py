"""Order records for P2 v2. Every arm sees all of them in its system prompt, and the
validator checks against the same table. Nothing here is hidden from any arm."""

from __future__ import annotations

ORDERS = {
    # order_id: (customer_id, item, qty, total)
    "ORD-5001": ("C-31", "Thermos Steel 500ml", 2, 36.00),
    "ORD-5002": ("C-31", "Mug Enamel", 4, 36.00),
    "ORD-5003": ("C-32", "Headphones Travel", 1, 79.00),
    "ORD-5004": ("C-33", "Notebook A5 Dotted", 10, 32.00),
    "ORD-5005": ("C-34", "Gadget Max", 1, 89.00),
    "ORD-5006": ("C-35", "Cable USB-C 1m", 3, 18.00),
    "ORD-5007": ("C-32", "Desk Lamp Arc", 1, 32.00),
    "ORD-5008": ("C-36", "Stapler Heavy", 2, 42.00),
}

CATALOG_WORDS = {"thermos", "mug", "headphones", "notebook", "gadget", "cable", "lamp", "stapler"}


def orders_text() -> str:
    lines = ["order_id | customer_id | item | units | total (USD)"]
    for oid, (cust, item, qty, total) in ORDERS.items():
        lines.append(f"{oid} | {cust} | {item} | {qty} | {total:.2f}")
    return "\n".join(lines)
