"""Order table the semantic validator checks extracted records against."""

from __future__ import annotations

ORDERS = {
    # order_id: (customer_id, item, qty, total)
    "ORD-3001": ("C-21", "Thermos Steel 500ml", 2, 36.00),
    "ORD-3002": ("C-21", "Mug Enamel", 4, 36.00),
    "ORD-3003": ("C-22", "Headphones Travel", 1, 79.00),
    "ORD-3004": ("C-23", "Notebook A5 Dotted", 10, 32.00),
    "ORD-3005": ("C-24", "Gadget Max", 1, 89.00),
    "ORD-3006": ("C-25", "Cable USB-C 1m", 3, 18.00),
    "ORD-3007": ("C-22", "Desk Lamp Arc", 1, 32.00),
    "ORD-3008": ("C-26", "Stapler Heavy", 2, 42.00),
}

CATALOG_WORDS = {"thermos", "mug", "headphones", "notebook", "gadget", "cable", "lamp", "stapler"}
