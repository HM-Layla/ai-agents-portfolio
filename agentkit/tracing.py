"""Minimal observability: every model call and tool call is written as one JSON line.

Traces answer the questions interviewers ask: how many steps, how many tokens,
how much did it cost, where did the latency go, which tool failed?
"""
from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from typing import Any

# USD per million tokens (input, output). Keep in sync with the provider's pricing page.
PRICING = {
    "claude-opus-5-5": (4.00, 20.00),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
}


class Tracer:
    def __init__(self, run_name: str, trace_dir: str | Path = "traces") -> None:
        self.run_id = f"{run_name}-{uuid.uuid4().hex[:8]}"
        self.path = Path(trace_dir) / f"{self.run_id}.jsonl"
        self.input_tokens = 0
        self.output_tokens = 0
        self.cost_usd = 0.0
        self.steps = 0
        self.tool_calls = 0
        self.tool_errors = 0

    def _write(self, event: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        event = {"ts": time.time(), "run_id": self.run_id, **event}
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(event, default=str) + "\n")

    def model_call(self, model: str, usage: Any, latency_s: float, stop_reason: str | None) -> None:
        inp = getattr(usage, "input_tokens", 0) or 0
        out = getattr(usage, "output_tokens", 0) or 0
        price_in, price_out = PRICING.get(model, (0.0, 0.0))
        cost = inp / 1e6 * price_in + out / 1e6 * price_out
        self.steps += 1
        self.input_tokens += inp
        self.output_tokens += out
        self.cost_usd += cost
        self._write({"type": "model_call", "model": model, "input_tokens": inp,
                     "output_tokens": out, "cost_usd": round(cost, 6),
                     "latency_s": round(latency_s, 3), "stop_reason": stop_reason})

    def tool_call(self, name: str, args: dict, result: str, is_error: bool, latency_s: float) -> None:
        self.tool_calls += 1
        self.tool_errors += int(is_error)
        self._write({"type": "tool_call", "tool": name, "args": args,
                     "result_preview": result[:300], "is_error": is_error,
                     "latency_s": round(latency_s, 3)})

    def summary(self) -> dict[str, Any]:
        return {"run_id": self.run_id, "steps": self.steps, "tool_calls": self.tool_calls,
                "tool_errors": self.tool_errors, "input_tokens": self.input_tokens,
                "output_tokens": self.output_tokens, "cost_usd": round(self.cost_usd, 4),
                "trace_file": str(self.path)}
