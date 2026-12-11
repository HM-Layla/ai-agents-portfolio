"""A small, explicit agent loop on the Claude Messages API.

Written by hand on purpose (instead of a framework) so every production concern
is visible and testable:

- tool dispatch with schema validation and `is_error` results
- parallel tool calls answered in ONE user message
- human-in-the-loop approval for dangerous tools
- step budget (no infinite loops)
- `pause_turn` (server tools), `max_tokens` and `refusal` stop reasons
- server-side refusal fallback
- JSONL tracing of tokens, cost and latency
"""
from __future__ import annotations

import os
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from .tools import Tool
from .tracing import Tracer

DEFAULT_MODEL = os.getenv("AGENT_MODEL", "claude-opus-5-5")
FALLBACK_BETA = "server-side-fallback-2026-07-01"

ApprovalFn = Callable[[str, dict], bool]


def deny_all(name: str, args: dict) -> bool:
    return False


def ask_in_terminal(name: str, args: dict) -> bool:
    answer = input(f"\n[approval needed] {name}({args}) -> run it? [y/N] ")
    return answer.strip().lower() in {"y", "yes", "o", "oui"}


@dataclass
class AgentResult:
    text: str
    stop_reason: str | None
    messages: list[dict[str, Any]]
    trace: dict[str, Any]


@dataclass
class Agent:
    name: str
    system: str
    tools: list[Tool] = field(default_factory=list)
    server_tools: list[dict[str, Any]] = field(default_factory=list)  # e.g. web_search
    model: str = DEFAULT_MODEL
    effort: str = "medium"
    max_steps: int = 15
    max_tokens: int = 16000
    approve: ApprovalFn = deny_all
    use_fallbacks: bool = True
    client: Any = None
    trace_dir: str = "traces"

    def __post_init__(self) -> None:
        if self.client is None:
            import anthropic  # imported lazily so tests run without credentials

            self.client = anthropic.Anthropic()
        self._by_name = {t.name: t for t in self.tools}

    # --- model call -------------------------------------------------------
    def _call_model(self, messages: list[dict[str, Any]]) -> Any:
        kwargs: dict[str, Any] = dict(
            model=self.model,
            max_tokens=self.max_tokens,
            system=self.system,
            messages=messages,
            output_config={"effort": self.effort},
        )
        tools = [t.to_api() for t in self.tools] + self.server_tools
        if tools:
            kwargs["tools"] = tools
        if self.use_fallbacks:
            kwargs["betas"] = [FALLBACK_BETA]
            kwargs["fallbacks"] = "default"
        return self.client.beta.messages.create(**kwargs)

    # --- tool execution ---------------------------------------------------
    def _run_tool(self, block: Any, tracer: Tracer) -> dict[str, Any]:
        start = time.perf_counter()
        args = dict(block.input or {})
        tool = self._by_name.get(block.name)
        is_error = False
        try:
            if tool is None:
                raise KeyError(f"Unknown tool: {block.name}")
            if tool.requires_approval and not self.approve(block.name, args):
                result = "The human operator DECLINED this action. Do not retry it; explain the next step instead."
                is_error = True
            else:
                result = tool(**args)
        except Exception as exc:  # the model sees the error and can recover
            result, is_error = f"Error: {type(exc).__name__}: {exc}", True
        tracer.tool_call(block.name, args, result, is_error, time.perf_counter() - start)
        out: dict[str, Any] = {"type": "tool_result", "tool_use_id": block.id, "content": result}
        if is_error:
            out["is_error"] = True
        return out

    # --- main loop --------------------------------------------------------
    def run(self, user_input: str | list[dict[str, Any]], history: list[dict[str, Any]] | None = None) -> AgentResult:
        tracer = Tracer(self.name, self.trace_dir)
        messages = list(history or [])
        messages.append({"role": "user", "content": user_input})
        response = None

        for _ in range(self.max_steps):
            start = time.perf_counter()
            response = self._call_model(messages)
            tracer.model_call(self.model, response.usage, time.perf_counter() - start, response.stop_reason)
            # Always append the full content (thinking, fallback and tool_use blocks included).
            messages.append({"role": "assistant", "content": response.content})

            if response.stop_reason == "pause_turn":  # server tool still working
                continue
            if response.stop_reason != "tool_use":
                break

            tool_blocks = [b for b in response.content if b.type == "tool_use"]
            # All results for parallel calls go back in a single user message.
            messages.append({"role": "user", "content": [self._run_tool(b, tracer) for b in tool_blocks]})
        else:
            return AgentResult("Stopped: step budget exhausted.", "max_steps", messages, tracer.summary())

        stop = response.stop_reason if response else None
        if stop == "refusal":
            text = "The model declined this request."
        else:
            text = "".join(b.text for b in response.content if b.type == "text").strip()
            if stop == "max_tokens":
                text += "\n\n[truncated: max_tokens reached]"
        return AgentResult(text, stop, messages, tracer.summary())
