# 03 · Customer-Support Agent with Guardrails & Human-in-the-Loop

A support agent that can **read and write a real database** (SQLite) — and is
designed so that it **cannot do damage**.

```
customer ─► find_customer ─► list_orders / get_order ─► issue_refund ──► [HUMAN APPROVAL] ──► DB write
                                                            │                      │
                                                   policy check in code      declined → agent explains
                                                            └──► create_ticket (escalation)
```

## What it demonstrates
- **Defense in depth** for agents with side effects:
  1. business rules enforced **in code** (`refund_eligibility`) — not in the prompt
  2. **human approval gate** (`@tool(requires_approval=True)`) before money moves
  3. **escalation** tool when the agent is out of scope
- Tool errors returned as `is_error` results so the model **recovers** instead of crashing
- Identity verification and data isolation instructions
- Fully **testable offline**: tests drive the agent with a scripted fake model

## Run
```bash
python -m projects.support_agent
```
Try: *"Hi, I'm ada@example.com, I was charged twice for Team, can I get a refund?"*
(o-1001 is refundable; o-1002 is 33 days old and will be refused by policy.)

## Ideas to extend
- Serve it behind FastAPI with a web chat and an approval queue for staff
- Add a red-team eval set: prompt injection in customer messages, social engineering for other users' data
