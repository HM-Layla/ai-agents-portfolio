# AI Agents Portfolio

> Four AI agents built the way they need to be built for production:
> **tool use, grounding, evals, guardrails, human-in-the-loop, observability and tests.**

![CI](https://github.com/HM-Layla/ai-agents-portfolio/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![LLM](https://img.shields.io/badge/LLM-Claude-orange)

| # | Project | Key skills shown |
|---|---|---|
| 01 | [**Deep Research Agent**](projects/research_agent) | server-side web search/fetch, multi-step planning, cited reports |
| 02 | [**Agentic RAG + Eval Harness**](projects/rag_agent) | BM25 from scratch, citations, abstention, 3-layer evals, LLM-as-judge |
| 03 | [**Support Agent with Guardrails**](projects/support_agent) | DB side effects, policy-in-code, human approval gate, escalation |
| 04 | [**Multi-Agent Code Reviewer**](projects/code_review) | parallel specialists, structured outputs (Pydantic), fan-out/fan-in |

All four share [`agentkit`](agentkit), a ~200-line agent harness written from scratch
instead of using a framework — so every production concern is explicit and unit-tested.

## Architecture

```
                         ┌───────────────────────── agentkit ─────────────────────────┐
 user input ──► Agent.run│ messages ─► Claude ─► stop_reason?                           │
                         │                 ├─ tool_use  ─► validate ─► approval gate ─► │
                         │                 │               run tool ─► tool_result(s) ──┘ (loop)
                         │                 ├─ pause_turn ─► continue (server tools)     │
                         │                 ├─ refusal    ─► server-side fallback model  │
                         │                 └─ end_turn   ─► answer                      │
                         │  Tracer: tokens · cost · latency · tool errors → traces/*.jsonl│
                         └────────────────────────────────────────────────────────────────┘
```

## Engineering decisions (what I'd discuss in an interview)

- **Own the loop.** A hand-written loop makes approval gates, budgets, tracing and error recovery
  explicit. In production I'd weigh this against a managed agent runtime (hosted loop + sandbox).
- **Rules in code, not in prompts.** The refund policy is enforced by the tool; the model can't
  be talked past it. Prompts guide behaviour; code guarantees it.
- **Errors are data.** Tool failures return `is_error` results so the model can recover instead
  of crashing the run.
- **Workflow vs. agent.** The code reviewer is a deterministic fan-out — cheaper and more
  predictable than a single autonomous agent. Use autonomy only where the path is unknown.
- **Evals first, cheapest first.** Deterministic retrieval metrics run in CI for free; the LLM
  judge only runs on demand.
- **Observability.** Every run writes a JSONL trace with steps, tokens, cost and latency.

## Quickstart

```bash
git clone https://github.com/HM-Layla/ai-agents-portfolio && cd ai-agents-portfolio
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
ant auth login        # or: export ANTHROPIC_API_KEY=...

pytest -q             # 17 offline tests, no API key needed
python -m projects.research_agent "State of small language models in 2026"
python -m projects.rag_agent
python -m projects.support_agent
python -m projects.code_review projects/code_review/sample.diff
```

Set `AGENT_MODEL` to change the model used by every agent (default `claude-opus-5-5`).

## Testing

The agent loop is tested **offline** with a scripted fake client (`tests/fakes.py`):
parallel tool calls, unknown tools, approval denial, step budget, refusals, and policy
enforcement on the support agent's database. CI runs lint, tests and the retrieval eval on every push.

## Roadmap
- [ ] FastAPI service + web UI for the support agent, with a staff approval queue
- [ ] Hybrid retrieval (BM25 + embeddings) with reciprocal rank fusion
- [ ] Prompt-injection red-team eval set
- [ ] MCP server exposing the support tools to any MCP client

## License
MIT
