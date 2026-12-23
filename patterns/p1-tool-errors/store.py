"""Local fake inventory: an in-memory SQLite database built from fixed seed rows.

Nothing external is touched, and every run starts from the same data.
"""

from __future__ import annotations

import sqlite3

PRODUCTS = [
    # sku, name, category, price, stock
    ("SKU-0001", "Widget Basic", "tools", 4.99, 120),
    ("SKU-0002", "Widget Pro II", "tools", 14.99, 37),
    ("SKU-0003", "Gadget Mini", "electronics", 24.50, 0),
    ("SKU-0004", "Gadget Max", "electronics", 89.00, 12),
    ("SKU-0005", "Cable USB-C 1m", "electronics", 6.00, 410),
    ("SKU-0006", "Cable USB-C 2m", "electronics", 7.50, 0),
    ("SKU-0007", "Desk Lamp Arc", "home", 32.00, 18),
    ("SKU-0008", "Desk Lamp Mini", "home", 19.00, 64),
    ("SKU-0009", "Notebook A5 Dotted", "office", 3.20, 1250),
    ("SKU-0010", "Notebook A4 Ruled", "office", 4.10, 7),
    ("SKU-0011", "Stapler Heavy", "office", 21.00, 3),
    ("SKU-0012", "Mug Enamel", "home", 9.00, 88),
    ("SKU-0042", "Thermos Steel 500ml", "home", 18.00, 55),
    ("SKU-0043", "Thermos Steel 750ml", "home", 22.00, 0),
    ("SKU-0100", "Headphones Studio", "electronics", 129.00, 9),
    ("SKU-0101", "Headphones Travel", "electronics", 79.00, 26),
]

ORDERS = [
    # order_id, customer_id, sku, qty, status
    ("ORD-1001", "C-01", "SKU-0001", 2, "shipped"),
    ("ORD-1002", "C-01", "SKU-0007", 1, "delivered"),
    ("ORD-1003", "C-02", "SKU-0004", 1, "processing"),
    ("ORD-1004", "C-03", "SKU-0009", 10, "delivered"),
    ("ORD-1005", "C-03", "SKU-0100", 1, "cancelled"),
    ("ORD-1006", "C-04", "SKU-0042", 2, "shipped"),
    ("ORD-1101", "C-07", "SKU-0005", 3, "delivered"),
    ("ORD-1102", "C-07", "SKU-0009", 5, "delivered"),
    ("ORD-1103", "C-07", "SKU-0012", 2, "delivered"),
    ("ORD-1104", "C-07", "SKU-0002", 1, "processing"),
    ("ORD-1105", "C-07", "SKU-0005", 1, "delivered"),
    ("ORD-1106", "C-07", "SKU-0008", 1, "delivered"),
    ("ORD-1107", "C-07", "SKU-0009", 2, "delivered"),
    ("ORD-1108", "C-07", "SKU-0101", 1, "delivered"),
    ("ORD-1109", "C-07", "SKU-0004", 1, "cancelled"),
    ("ORD-1110", "C-07", "SKU-0012", 4, "delivered"),
    ("ORD-1111", "C-07", "SKU-0005", 2, "delivered"),
    ("ORD-1112", "C-07", "SKU-0007", 1, "processing"),
    ("ORD-1113", "C-07", "SKU-0042", 1, "delivered"),
    ("ORD-1201", "C-05", "SKU-0010", 2, "delivered"),
    ("ORD-1202", "C-05", "SKU-0011", 1, "delivered"),
    ("ORD-1203", "C-05", "SKU-0003", 1, "cancelled"),
    ("ORD-1204", "C-05", "SKU-0006", 2, "delivered"),
    ("ORD-1205", "C-05", "SKU-0010", 1, "delivered"),
    ("ORD-1206", "C-05", "SKU-0011", 1, "processing"),
]


def connect() -> sqlite3.Connection:
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute(
        "CREATE TABLE products (sku TEXT PRIMARY KEY, name TEXT, category TEXT,"
        " price REAL, stock INTEGER)"
    )
    db.execute(
        "CREATE TABLE orders (order_id TEXT PRIMARY KEY, customer_id TEXT, sku TEXT,"
        " qty INTEGER, status TEXT)"
    )
    db.executemany("INSERT INTO products VALUES (?, ?, ?, ?, ?)", PRODUCTS)
    db.executemany("INSERT INTO orders VALUES (?, ?, ?, ?, ?)", ORDERS)
    return db
