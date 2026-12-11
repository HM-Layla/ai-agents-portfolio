"""Dependency-free BM25 retriever over Markdown files, chunked by heading.

Kept deliberately simple so the retrieval logic is readable and unit-testable.
Swap in embeddings + a vector DB (pgvector, Qdrant) behind the same interface for hybrid search.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

_TOKEN = re.compile(r"[a-z0-9]+")
_STOP = set("a an the and or of to in on for is are be with by as at it this that from how what do does can".split())


def tokenize(text: str) -> list[str]:
    return [t for t in _TOKEN.findall(text.lower()) if t not in _STOP]


@dataclass
class Chunk:
    id: str
    source: str
    heading: str
    text: str


def chunk_markdown(path: Path) -> list[Chunk]:
    chunks, heading, buf = [], path.stem, []

    def flush() -> None:
        body = "\n".join(buf).strip()
        if body:
            chunks.append(Chunk(f"{path.stem}#{len(chunks)}", path.name, heading, body))

    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            flush()
            heading, buf = line.lstrip("# ").strip(), []
        else:
            buf.append(line)
    flush()
    return chunks


class BM25Index:
    def __init__(self, chunks: list[Chunk], k1: float = 1.5, b: float = 0.75) -> None:
        self.chunks = chunks
        self.by_id = {c.id: c for c in chunks}
        self.k1, self.b = k1, b
        self.docs = [Counter(tokenize(f"{c.heading} {c.text}")) for c in chunks]
        self.lengths = [sum(d.values()) for d in self.docs]
        self.avgdl = sum(self.lengths) / max(len(self.lengths), 1)
        df = Counter(term for d in self.docs for term in d)
        n = len(chunks)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    @classmethod
    def from_dir(cls, directory: str | Path) -> BM25Index:
        chunks = [c for p in sorted(Path(directory).glob("*.md")) for c in chunk_markdown(p)]
        return cls(chunks)

    def search(self, query: str, top_k: int = 4) -> list[tuple[Chunk, float]]:
        terms = tokenize(query)
        scores = []
        for i, doc in enumerate(self.docs):
            s = 0.0
            for t in terms:
                if t not in doc:
                    continue
                tf = doc[t]
                denom = tf + self.k1 * (1 - self.b + self.b * self.lengths[i] / self.avgdl)
                s += self.idf[t] * tf * (self.k1 + 1) / denom
            if s > 0:
                scores.append((self.chunks[i], s))
        return sorted(scores, key=lambda x: x[1], reverse=True)[:top_k]
