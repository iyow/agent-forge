# tests/runtime/test_nodes.py
"""Tests for reason_node and tool_node in isolation — covers RUNTIME-01, RUNTIME-02, RUNTIME-03."""
import pytest
from unittest.mock import AsyncMock, patch
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from eeagentforge.runtime.state import AgentState, StepLog
from eeagentforge.runtime.nodes import build_nodes
from tests.runtime.conftest import make_definition


async def test_reason_node_calls_llm_and_increments_steps(stub_llm):
    """reason_node must call llm.ainvoke and return steps incremented by 1."""
    definition = make_definition()
    reason_node, _ = build_nodes(llm=stub_llm, tools={}, definition=definition)
    state: AgentState = {
        "messages": [HumanMessage(content="hi")],
        "steps": 0,
        "logs": [],
    }
    result = await reason_node(state)
    assert result["steps"] == 1
    assert len(result["logs"]) == 1
    assert isinstance(result["logs"][0], StepLog)


async def test_reason_node_enforces_max_steps(stub_llm):
    """reason_node must return partial result when steps >= max_steps (D-16, D-17)."""
    definition = make_definition(max_steps=2)
    reason_node, _ = build_nodes(llm=stub_llm, tools={}, definition=definition)
    state: AgentState = {
        "messages": [HumanMessage(content="hi")],
        "steps": 2,  # already at limit
        "logs": [],
    }
    result = await reason_node(state)
    last_msg = result["messages"][-1]
    assert "[max_steps reached]" in last_msg.content
    # LLM should NOT have been called
    stub_llm.ainvoke.assert_not_called()


async def test_tool_node_dispatches_tool_and_returns_observation():
    """tool_node must call the registered tool and return a ToolMessage observation."""
    from langchain_core.tools import tool as lc_tool

    @lc_tool
    async def echo(text: str) -> str:
        """Returns input unchanged."""
        return text

    # Simulate AIMessage with a tool call
    tool_call = {"id": "call_001", "name": "echo", "args": {"text": "hello"}}
    state: AgentState = {
        "messages": [AIMessage(content="", tool_calls=[tool_call])],
        "steps": 1,
        "logs": [],
    }
    definition = make_definition(tools=["echo"])
    _, tool_node = build_nodes(llm=AsyncMock(), tools={"echo": echo}, definition=definition)
    result = await tool_node(state)
    msgs = result["messages"]
    assert len(msgs) == 1
    assert isinstance(msgs[0], ToolMessage)
    assert msgs[0].content == "hello"
    assert msgs[0].tool_call_id == "call_001"


async def test_tool_node_returns_error_string_on_exception():
    """tool_node must catch exceptions and return 'error: ...' as observation (D-09, RUNTIME-03)."""
    from langchain_core.tools import tool as lc_tool

    @lc_tool
    async def broken_tool(x: str) -> str:
        """Always raises."""
        raise RuntimeError("boom")

    tool_call = {"id": "call_002", "name": "broken_tool", "args": {"x": "input"}}
    state: AgentState = {
        "messages": [AIMessage(content="", tool_calls=[tool_call])],
        "steps": 1,
        "logs": [],
    }
    definition = make_definition(tools=["broken_tool"])
    _, tool_node = build_nodes(
        llm=AsyncMock(), tools={"broken_tool": broken_tool}, definition=definition
    )
    result = await tool_node(state)
    msgs = result["messages"]
    assert len(msgs) == 1
    assert msgs[0].content.startswith("error:")
    assert "boom" in msgs[0].content
