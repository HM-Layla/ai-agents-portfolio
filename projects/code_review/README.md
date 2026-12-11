# 04 · Multi-Agent Code Reviewer

Three specialist agents (security, correctness, performance) review a diff **in parallel**;
their structured findings are merged, de-duplicated and ranked into a PR comment.

```
              ┌──► security reviewer ────┐
git diff ─────┼──► correctness reviewer ─┼──► dedupe + rank ──► Markdown PR comment
              └──► performance reviewer ─┘
         (parallel, Pydantic-typed outputs)
```

## What it demonstrates
- **Multi-agent orchestration** as a deterministic fan-out / fan-in workflow (and *why* that beats one free-roaming agent here: cost, latency, predictability)
- **Structured outputs** with Pydantic (`client.messages.parse`) — no regex parsing of LLM text
- Concurrency with `ThreadPoolExecutor`
- A ready-to-use **GitHub Action** idea: post the Markdown as a PR comment

## Run
```bash
python -m projects.code_review projects/code_review/sample.diff
git diff main | python -m projects.code_review
```
`sample.diff` contains planted bugs: SQL injection, hardcoded secret, unsafe `pickle`, N+1 queries, division by zero.
A good run should catch all five.

## Ideas to extend
- Run as a GitHub Action on every PR (see `.github/workflows/` for the CI pattern)
- Measure precision/recall on a set of diffs with known planted bugs
