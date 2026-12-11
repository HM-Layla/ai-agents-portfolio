"""Multi-agent code review: parallel specialist reviewers + an aggregator.

Orchestration is plain code (a deterministic fan-out / fan-in workflow), while each
specialist is an LLM call constrained to a Pydantic schema. This is cheaper, faster and
more predictable than letting one agent "decide" to review everything.
"""
from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Literal

from pydantic import BaseModel, Field

MODEL = os.getenv("AGENT_MODEL", "claude-opus-5-5")
SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}


class Finding(BaseModel):
    file: str
    line: int = Field(description="Line number in the new version of the file, 0 if unknown")
    severity: Literal["critical", "high", "medium", "low"]
    title: str
    explanation: str
    suggested_fix: str


class Review(BaseModel):
    findings: list[Finding]


SPECIALISTS: dict[str, str] = {
    "security": "You are an application-security reviewer. Look for injection, authn/authz flaws, "
                "secrets in code, unsafe deserialization, SSRF, path traversal, missing input validation.",
    "correctness": "You are a senior engineer hunting bugs: logic errors, off-by-one, unhandled None/"
                   "exceptions, race conditions, wrong edge cases, broken error handling.",
    "performance": "You are a performance reviewer: N+1 queries, quadratic loops, blocking I/O in hot "
                   "paths, unbounded memory, missing pagination or caching.",
}

RULES = ("Report only real, specific problems visible in the diff, with a concrete fix. "
         "No style nitpicks. If there is nothing worth reporting, return an empty list.")


def run_specialist(client: Any, role: str, diff: str) -> list[Finding]:
    resp = client.messages.parse(
        model=MODEL,
        max_tokens=16000,
        system=f"{SPECIALISTS[role]}\n{RULES}",
        output_config={"effort": "high"},
        messages=[{"role": "user", "content": f"Review this diff:\n<diff>\n{diff}\n</diff>"}],
        output_format=Review,
    )
    if resp.stop_reason == "refusal" or resp.parsed_output is None:
        return []
    return resp.parsed_output.findings


def dedupe(findings: list[Finding]) -> list[Finding]:
    """Keep the most severe finding per (file, line, normalised title)."""
    best: dict[tuple, Finding] = {}
    for f in findings:
        key = (f.file, f.line, f.title.lower().strip()[:40])
        if key not in best or SEVERITY_ORDER[f.severity] < SEVERITY_ORDER[best[key].severity]:
            best[key] = f
    return sorted(best.values(), key=lambda f: (SEVERITY_ORDER[f.severity], f.file, f.line))


def review(diff: str, client: Any = None) -> dict[str, list[Finding]]:
    if client is None:
        import anthropic

        client = anthropic.Anthropic()
    with ThreadPoolExecutor(max_workers=len(SPECIALISTS)) as pool:
        futures = {role: pool.submit(run_specialist, client, role, diff) for role in SPECIALISTS}
        return {role: fut.result() for role, fut in futures.items()}


def to_markdown(by_role: dict[str, list[Finding]]) -> str:
    tagged = [(role, f) for role, fs in by_role.items() for f in fs]
    unique = dedupe([f for _, f in tagged])
    if not unique:
        return "## AI review\n\nNo significant issues found."
    role_of = {id(f): r for r, f in tagged}
    lines = ["## AI review", "", "| Severity | Location | Issue | Reviewer |", "|---|---|---|---|"]
    lines += [f"| {f.severity} | `{f.file}:{f.line}` | {f.title} | {role_of.get(id(f), '-')} |" for f in unique]
    for f in unique:
        lines += ["", f"### {f.severity.upper()} · {f.title}", f"`{f.file}:{f.line}`", "", f.explanation,
                  "", f"**Suggested fix:** {f.suggested_fix}"]
    return "\n".join(lines)
