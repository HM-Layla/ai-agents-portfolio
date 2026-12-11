# 01 · Deep Research Agent

An autonomous agent that turns a question into a **cited research report**.

```
question ──► plan sub-questions ──► web_search ──► web_fetch (read sources)
                                         ▲                 │
                                         └── cross-check ◄─┘
                                                   │
                                           save_report(.md)
```

## What it demonstrates
- **Server-side tools** (`web_search`, `web_fetch`) mixed with a **custom tool** (`save_report`)
- Handling the `pause_turn` stop reason when server tools run long
- Prompting for **process** (decompose → gather → cross-check → write), not just output
- Budgets: `max_uses` per tool and a `max_steps` ceiling on the loop
- Per-run trace with tokens, cost and latency (`traces/*.jsonl`)

## Run
```bash
python -m projects.research_agent "What are the trade-offs between RAG and long-context models?"
```
The report is written to `reports/<slug>.md`.

## Ideas to extend
- Add a "critic" pass that scores the report for unsupported claims before saving
- Cache fetched pages to cut cost on repeated topics
