"""Agentic RAG: the model decides what to search, reformulates, reads, and cites."""
from __future__ import annotations

from pathlib import Path

from agentkit import Agent, tool

from .retriever import BM25Index

DOCS_DIR = Path(__file__).parent / "docs"

SYSTEM = """You answer questions about the company knowledge base, and ONLY from it.
- Use search_docs (try 2-3 reformulations if results are weak), then read_chunk for full text.
- Every factual sentence must end with a citation like [policies#2].
- If the knowledge base does not contain the answer, say exactly:
  "I don't know based on the available documents." Never guess.
- Be concise: 1-4 sentences unless the user asks for more."""


def build_agent(docs_dir: Path = DOCS_DIR, **overrides) -> Agent:
    index = BM25Index.from_dir(docs_dir)

    @tool
    def search_docs(query: str, top_k: int) -> list[dict]:
        """BM25 keyword search over the knowledge base. Returns chunk ids, headings, snippets. top_k: 1-8."""
        hits = index.search(query, max(1, min(top_k, 8)))
        return [{"chunk_id": c.id, "heading": c.heading, "score": round(s, 2), "snippet": c.text[:200]}
                for c, s in hits] or [{"note": "no results; try different keywords"}]

    @tool
    def read_chunk(chunk_id: str) -> str:
        """Return the full text of a chunk by id (e.g. 'policies#2')."""
        chunk = index.by_id.get(chunk_id)
        if chunk is None:
            raise KeyError(f"No chunk with id {chunk_id!r}")
        return f"[{chunk.id}] {chunk.heading}\n{chunk.text}"

    return Agent(name="rag", system=SYSTEM, tools=[search_docs, read_chunk], max_steps=10, **overrides)
