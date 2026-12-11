"""A tiny SQLite 'production database' for the support agent demo (fictional data)."""
from __future__ import annotations

import sqlite3
from datetime import date, timedelta

SCHEMA = """
CREATE TABLE customers (id TEXT PRIMARY KEY, name TEXT, email TEXT UNIQUE, plan TEXT);
CREATE TABLE orders (
    id TEXT PRIMARY KEY, customer_id TEXT REFERENCES customers(id),
    plan TEXT, billing TEXT, amount_eur REAL, charged_on TEXT, status TEXT
);
CREATE TABLE tickets (id INTEGER PRIMARY KEY AUTOINCREMENT, customer_id TEXT, summary TEXT, priority TEXT);
"""


def connect(today: date | None = None) -> sqlite3.Connection:
    today = today or date.today()
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    conn.executemany("INSERT INTO customers VALUES (?,?,?,?)", [
        ("c1", "Ada Martin", "ada@example.com", "Team"),
        ("c2", "Yanis Benali", "yanis@example.com", "Starter"),
    ])
    d = lambda n: (today - timedelta(days=n)).isoformat()  # noqa: E731
    conn.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?,?)", [
        ("o-1001", "c1", "Team", "monthly", 79.0, d(3), "paid"),
        ("o-1002", "c1", "Team", "monthly", 79.0, d(33), "paid"),
        ("o-2001", "c2", "Starter", "annual", 190.0, d(12), "paid"),
        ("o-2002", "c2", "Starter", "annual", 190.0, d(400), "paid"),
    ])
    conn.commit()
    return conn


def refund_eligibility(order: sqlite3.Row, today: date | None = None) -> tuple[bool, str]:
    """Business rules live in code, not in the prompt: the model cannot talk its way past them."""
    today = today or date.today()
    if order["status"] != "paid":
        return False, f"order status is '{order['status']}'"
    age = (today - date.fromisoformat(order["charged_on"])).days
    if order["billing"] == "monthly":
        return (age <= 7, f"monthly charge is {age} days old (limit 7)")
    return (age <= 30, f"annual charge is {age} days old (limit 30, pro rata)")
