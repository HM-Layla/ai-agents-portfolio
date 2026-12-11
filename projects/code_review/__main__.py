"""Review a diff with three parallel specialist agents.

    git diff main | python -m projects.code_review          # from stdin
    python -m projects.code_review projects/code_review/sample.diff
"""
from __future__ import annotations

import sys
from pathlib import Path

from .review import review, to_markdown


def main() -> None:
    diff = Path(sys.argv[1]).read_text(encoding="utf-8") if len(sys.argv) > 1 else sys.stdin.read()
    if not diff.strip():
        sys.exit("Empty diff.")
    print(to_markdown(review(diff)))


if __name__ == "__main__":
    main()
