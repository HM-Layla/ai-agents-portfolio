"""Evaluation harness for the RAG agent.

Three layers, cheapest first:
1. Retrieval hit@k  - deterministic, no LLM: does BM25 surface the right chunk?
2. Answer checks     - deterministic: expected keywords present, correct citation, abstains when it should.
3. LLM judge         - structured output: is every claim supported by the cited text?

    python -m projects.rag_agent.eval            # full eval (calls the API)
    python -m projects.rag_agent.eval --retrieval-only
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from pydantic import BaseModel

from .agent import DOCS_DIR, build_agent
from .retriever import BM25Index

EVAL_FILE = Path(__file__).parent / "eval_set.jsonl"
ABSTAIN = "i don't know based on the available documents"


class Verdict(BaseModel):
    faithful: bool
    reasoning: str


def load_cases() -> list[dict]:
    return [json.loads(line) for line in EVAL_FILE.read_text(encoding="utf-8").splitlines() if line.strip()]


def retrieval_hit_rate(index: BM25Index, cases: list[dict], k: int = 3) -> float:
    scored = [c for c in cases if c["source_chunk"]]
    hits = sum(any(ch.id == c["source_chunk"] for ch, _ in index.search(c["question"], k)) for c in scored)
    return hits / len(scored)


def judge(client, question: str, answer: str, context: str) -> Verdict:
    resp = client.messages.parse(
        model="claude-opus-5-5",
        max_tokens=2000,
        output_config={"effort": "low"},
        messages=[{"role": "user", "content": (
            "You grade a RAG system. Is EVERY factual claim in the answer supported by the context? "
            f"\n<question>{question}</question>\n<context>{context}</context>\n<answer>{answer}</answer>")}],
        output_format=Verdict,
    )
    return resp.parsed_output


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--retrieval-only", action="store_true")
    args = parser.parse_args()

    cases = load_cases()
    index = BM25Index.from_dir(DOCS_DIR)
    print(f"Retrieval hit@3: {retrieval_hit_rate(index, cases):.0%}")
    if args.retrieval_only:
        return

    import anthropic

    client = anthropic.Anthropic()
    agent = build_agent(client=client)
    rows, total_cost = [], 0.0
    for case in cases:
        result = agent.run(case["question"])
        total_cost += result.trace["cost_usd"]
        answer = result.text
        low = answer.lower()
        if case["source_chunk"] is None:
            passed, verdict = ABSTAIN in low, None
        else:
            cited = set(re.findall(r"\[([\w-]+#\d+)\]", answer))
            kw_ok = all(k.lower() in low for k in case["expected_keywords"])
            cite_ok = case["source_chunk"] in cited
            context = "\n\n".join(index.by_id[c].text for c in cited if c in index.by_id)
            verdict = judge(client, case["question"], answer, context)
            passed = kw_ok and cite_ok and verdict.faithful
        rows.append({"id": case["id"], "passed": passed, "steps": result.trace["steps"],
                     "judge": verdict.reasoning if verdict else "abstention case"})
        print(f"{'PASS' if passed else 'FAIL'}  {case['id']}: {case['question']}")

    score = sum(r["passed"] for r in rows) / len(rows)
    print(f"\nEnd-to-end pass rate: {score:.0%}  |  total cost: ${total_cost:.3f}")
    Path("eval_results.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
