"""Customer-support agent with real side effects, guarded three ways:

1. Hard business rules enforced in tool code (refund eligibility).
2. Human-in-the-loop approval before any money moves.
3. Escalation path to a human ticket when the agent is out of its depth.
"""
from __future__ import annotations

import sqlite3
from datetime import date

from agentkit import Agent, ApprovalFn, deny_all, tool

from .db import connect, refund_eligibility

SYSTEM = """You are the support agent for Helio Cloud (a fictional SaaS).
- Verify identity first: look the customer up by email before discussing any account data.
- Never reveal data of a customer other than the one you verified.
- For refunds, check the order with get_order, then call issue_refund. The tool enforces policy;
  if it refuses, explain the reason kindly and offer alternatives.
- Escalate with create_ticket when: the customer is angry after 2 attempts, asks for legal/security
  matters, or the request is outside your tools.
- Be warm, brief, and concrete. Never invent order ids, amounts or policies."""


def build_agent(conn: sqlite3.Connection | None = None, approve: ApprovalFn = deny_all,
                today: date | None = None, **overrides) -> Agent:
    db = conn or connect(today)

    @tool
    def find_customer(email: str) -> dict:
        """Find a customer by email. Returns id, name and plan, or an error if not found."""
        row = db.execute("SELECT id, name, plan FROM customers WHERE lower(email)=lower(?)", (email,)).fetchone()
        if row is None:
            raise LookupError("No customer with this email.")
        return dict(row)

    @tool
    def list_orders(customer_id: str) -> list[dict]:
        """List a verified customer's orders (most recent first)."""
        rows = db.execute("SELECT id, plan, billing, amount_eur, charged_on, status FROM orders "
                          "WHERE customer_id=? ORDER BY charged_on DESC", (customer_id,)).fetchall()
        return [dict(r) for r in rows]

    @tool
    def get_order(order_id: str) -> dict:
        """Get one order and whether it is eligible for a refund under policy."""
        row = db.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
        if row is None:
            raise LookupError(f"Order {order_id} not found.")
        ok, why = refund_eligibility(row, today)
        return {**dict(row), "refund_eligible": ok, "eligibility_reason": why}

    @tool(requires_approval=True)
    def issue_refund(order_id: str, reason: str) -> str:
        """Refund an order. Requires human approval. Fails if the order is not eligible under policy."""
        row = db.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
        if row is None:
            raise LookupError(f"Order {order_id} not found.")
        ok, why = refund_eligibility(row, today)
        if not ok:
            raise PermissionError(f"Refund not allowed by policy: {why}.")
        db.execute("UPDATE orders SET status='refunded' WHERE id=?", (order_id,))
        db.commit()
        return f"Refunded {row['amount_eur']:.2f} EUR for {order_id}. Reason logged: {reason}"

    @tool
    def create_ticket(customer_id: str, summary: str, priority: str) -> str:
        """Escalate to a human agent. priority is one of: low, normal, urgent."""
        if priority not in {"low", "normal", "urgent"}:
            raise ValueError("priority must be low, normal or urgent")
        cur = db.execute("INSERT INTO tickets (customer_id, summary, priority) VALUES (?,?,?)",
                         (customer_id, summary, priority))
        db.commit()
        return f"Ticket #{cur.lastrowid} created ({priority}). A human will reply within 24h."

    return Agent(name="support", system=SYSTEM, approve=approve, max_steps=12,
                 tools=[find_customer, list_orders, get_order, issue_refund, create_ticket], **overrides)
