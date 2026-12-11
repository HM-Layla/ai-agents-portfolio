# 02 · Agentic RAG with an Evaluation Harness

A question-answering agent over a company knowledge base that **cites every claim**
and **refuses to guess**, plus an eval suite that measures it.

```
question ──► search_docs (BM25) ──► weak results? reformulate ──► read_chunk ──► cited answer
                                                                       │
                     eval: retrieval hit@3 → keyword + citation checks → LLM judge (faithfulness)
```

## What it demonstrates
- **Agentic retrieval**: the model chooses queries, reformulates, and decides when it has enough
- A readable **BM25 retriever** written from scratch (no black box), unit-tested
- **Grounding**: mandatory `[chunk-id]` citations and an explicit abstention phrase
- **Evals in three layers**, cheapest first: deterministic retrieval metric → deterministic answer checks → LLM-as-judge with **structured output** (Pydantic)
- Unanswerable questions in the eval set to measure hallucination

## Run
```bash
python -m projects.rag_agent                      # chat
python -m projects.rag_agent.eval --retrieval-only # free, no API calls
python -m projects.rag_agent.eval                  # end-to-end (uses the API)
```

## Results
| Metric | Score |
|---|---|
| Retrieval hit@3 (BM25) | 100% (10/10) |
| End-to-end pass rate | _run `eval` and paste your number here_ |

## Ideas to extend
- Hybrid search: add embeddings and fuse scores (reciprocal rank fusion)
- Grow the eval set to 50+ cases from real user questions; track scores in CI
