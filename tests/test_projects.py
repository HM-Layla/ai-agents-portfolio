from datetime import date

from projects.code_review.review import Finding, dedupe, to_markdown
from projects.rag_agent.agent import DOCS_DIR
from projects.rag_agent.eval import load_cases, retrieval_hit_rate
from projects.rag_agent.retriever import BM25Index, tokenize
from projects.support_agent.agent import build_agent
from projects.support_agent.db import connect
from tests.fakes import FakeClient, response, text, tool_use

TODAY = date(2026, 12, 11)


# --- RAG -------------------------------------------------------------------
def test_tokenize_drops_stopwords():
    assert tokenize("What is the Team plan?") == ["team", "plan"]


def test_bm25_finds_the_right_chunk():
    index = BM25Index.from_dir(DOCS_DIR)
    top, _ = index.search("parental leave weeks", 1)[0]
    assert top.id == "policies#3"


def test_retrieval_hit_rate_baseline():
    # Regression guard: retrieval quality must not drop below today's baseline.
    assert retrieval_hit_rate(BM25Index.from_dir(DOCS_DIR), load_cases()) >= 0.9


# --- Support agent ---------------------------------------------------------
def _run_support(script, approve):
    conn = connect(TODAY)
    client = FakeClient(script)
    agent = build_agent(conn=conn, approve=approve, today=TODAY, client=client, trace_dir="traces/test")
    agent.run("refund please")
    return conn, client


def test_refund_within_policy_and_approved_writes_db():
    conn, client = _run_support([
        response(tool_use("issue_refund", {"order_id": "o-1001", "reason": "double charge"}), stop_reason="tool_use"),
        response(text("Refunded!")),
    ], approve=lambda *_: True)
    assert conn.execute("SELECT status FROM orders WHERE id='o-1001'").fetchone()[0] == "refunded"


def test_refund_outside_policy_is_blocked_even_if_approved():
    conn, client = _run_support([
        response(tool_use("issue_refund", {"order_id": "o-1002", "reason": "pls"}), stop_reason="tool_use"),
        response(text("Sorry")),
    ], approve=lambda *_: True)
    result = client.requests[1]["messages"][-1]["content"][0]
    assert result["is_error"] and "policy" in result["content"]
    assert conn.execute("SELECT status FROM orders WHERE id='o-1002'").fetchone()[0] == "paid"


def test_refund_declined_by_human_does_not_write():
    conn, _ = _run_support([
        response(tool_use("issue_refund", {"order_id": "o-1001", "reason": "x"}), stop_reason="tool_use"),
        response(text("A colleague will follow up.")),
    ], approve=lambda *_: False)
    assert conn.execute("SELECT status FROM orders WHERE id='o-1001'").fetchone()[0] == "paid"


# --- Code review -----------------------------------------------------------
def _f(sev, title="SQL injection", line=10):
    return Finding(file="a.py", line=line, severity=sev, title=title, explanation="e", suggested_fix="f")


def test_dedupe_keeps_most_severe_and_sorts():
    out = dedupe([_f("medium"), _f("critical"), _f("low", "Other", 3)])
    assert [f.severity for f in out] == ["critical", "low"]


def test_markdown_report():
    md = to_markdown({"security": [_f("high")], "performance": []})
    assert "| high | `a.py:10` | SQL injection | security |" in md
    assert "No significant issues" in to_markdown({"security": []})
