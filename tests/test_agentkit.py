from typing import Literal

import pytest

from agentkit import Agent, tool
from tests.fakes import FakeClient, response, text, tool_use


@tool
def add(a: int, b: int) -> int:
    """Add two integers."""
    return a + b


@tool(requires_approval=True)
def delete_everything(confirm: bool) -> str:
    """Dangerous."""
    return "deleted"


def make_agent(client, tools, tmp_path, **kw):
    return Agent(name="t", system="s", tools=tools, client=client, trace_dir=str(tmp_path), **kw)


def test_schema_is_strict_and_typed():
    @tool
    def f(name: str, tags: list[str], mode: Literal["a", "b"], score: float) -> str:
        """Doc."""
        return ""

    s = f.to_api()
    assert s["strict"] is True
    assert s["input_schema"]["additionalProperties"] is False
    assert s["input_schema"]["required"] == ["name", "tags", "mode", "score"]
    assert s["input_schema"]["properties"]["tags"] == {"type": "array", "items": {"type": "string"}}
    assert s["input_schema"]["properties"]["mode"]["enum"] == ["a", "b"]


def test_tool_rejects_bad_arguments():
    with pytest.raises(ValueError):
        add(a=1)


def test_loop_runs_tool_and_returns_final_text(tmp_path):
    client = FakeClient([
        response(tool_use("add", {"a": 2, "b": 3}), stop_reason="tool_use"),
        response(text("The answer is 5.")),
    ])
    result = make_agent(client, [add], tmp_path).run("2+3?")
    assert result.text == "The answer is 5."
    tool_result = client.requests[1]["messages"][-1]["content"][0]
    assert tool_result == {"type": "tool_result", "tool_use_id": "tu_1", "content": "5"}
    assert result.trace["steps"] == 2 and result.trace["tool_calls"] == 1


def test_parallel_tool_results_go_in_one_message(tmp_path):
    client = FakeClient([
        response(tool_use("add", {"a": 1, "b": 1}, "x"), tool_use("add", {"a": 2, "b": 2}, "y"),
                 stop_reason="tool_use"),
        response(text("done")),
    ])
    make_agent(client, [add], tmp_path).run("go")
    last = client.requests[1]["messages"][-1]
    assert last["role"] == "user"
    assert [r["tool_use_id"] for r in last["content"]] == ["x", "y"]


def test_tool_errors_are_reported_not_raised(tmp_path):
    client = FakeClient([
        response(tool_use("nope", {}), stop_reason="tool_use"),
        response(text("recovered")),
    ])
    result = make_agent(client, [add], tmp_path).run("go")
    err = client.requests[1]["messages"][-1]["content"][0]
    assert err["is_error"] is True and "Unknown tool" in err["content"]
    assert result.text == "recovered"


def test_approval_gate_blocks_dangerous_tool(tmp_path):
    client = FakeClient([
        response(tool_use("delete_everything", {"confirm": True}), stop_reason="tool_use"),
        response(text("ok, I won't")),
    ])
    make_agent(client, [delete_everything], tmp_path).run("wipe it")  # default: deny_all
    res = client.requests[1]["messages"][-1]["content"][0]
    assert res["is_error"] is True and "DECLINED" in res["content"]


def test_step_budget_stops_runaway_loops(tmp_path):
    client = FakeClient([response(tool_use("add", {"a": 1, "b": 1}), stop_reason="tool_use")] * 3)
    result = make_agent(client, [add], tmp_path, max_steps=3).run("loop")
    assert result.stop_reason == "max_steps"


def test_refusal_is_handled(tmp_path):
    client = FakeClient([response(stop_reason="refusal")])
    result = make_agent(client, [], tmp_path).run("bad")
    assert result.stop_reason == "refusal" and "declined" in result.text


def test_request_uses_fallbacks_and_effort(tmp_path):
    client = FakeClient([response(text("hi"))])
    make_agent(client, [add], tmp_path, effort="low").run("hi")
    req = client.requests[0]
    assert req["fallbacks"] == "default" and req["output_config"] == {"effort": "low"}
