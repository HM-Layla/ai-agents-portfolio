"""Deep-research agent: searches the web, reads sources, writes a cited Markdown report.

    python -m projects.research_agent "What are the trade-offs between RAG and long-context models?"
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from agentkit import Agent, tool

REPORTS = Path("reports")

SYSTEM = """You are a meticulous research analyst.
Process:
1. Break the question into 3-5 sub-questions.
2. Use web_search to find sources, then web_fetch to read the most relevant ones in full.
   Prefer primary sources (papers, official docs, filings) over blogs.
3. Cross-check every key claim against at least two sources; flag disagreements.
4. Call save_report exactly once with the final report, then reply with a 3-line summary.

Report format (Markdown): title, TL;DR (3 bullets), findings by sub-question,
"Open questions / uncertainty" section, numbered "Sources" list. Cite inline as [1], [2]."""


@tool
def save_report(filename: str, markdown: str) -> str:
    """Save the final research report as a Markdown file. `filename` is a short slug without extension."""
    slug = re.sub(r"[^a-z0-9-]+", "-", filename.lower()).strip("-")[:60] or "report"
    REPORTS.mkdir(exist_ok=True)
    path = REPORTS / f"{slug}.md"
    path.write_text(markdown, encoding="utf-8")
    return f"Saved {len(markdown)} characters to {path}"


def build_agent(**overrides) -> Agent:
    return Agent(
        name="research",
        system=SYSTEM,
        tools=[save_report],
        server_tools=[
            {"type": "web_search_20260318", "name": "web_search", "max_uses": 8},
            {"type": "web_fetch_20260318", "name": "web_fetch", "max_uses": 6},
        ],
        effort="high",
        max_steps=25,
        **overrides,
    )


def main() -> None:
    question = " ".join(sys.argv[1:]) or input("Research question: ")
    result = build_agent().run(question)
    print(result.text)
    print("\n--- run stats ---")
    print(json.dumps(result.trace, indent=2))


if __name__ == "__main__":
    main()
