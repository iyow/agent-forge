# tests/tools/test_tool_error.py
"""Tests for tool error isolation — covers RUNTIME-03.

Verifies that a failing tool produces an error observation string,
not an unhandled exception that crashes the agent.
"""
import pytest
from langchain_core.messages import AIMessage
from langchain_core.tools import tool as lc_tool

from eeagentforge.runtime.state import AgentState
from eeagentforge.runtime.nodes import build_nodes
from tests.runtime.conftest import make_definition
from unittest.mock import AsyncMock


async def test_error_returned_as_observation():
    """RUNTIME-03: tool exception is returned as 'error: ...' observation string."""
    @lc_tool
    async def always_fails(msg: str) -> str:
        """Fails every time."""
        raise RuntimeError("intentional failure")

    tool_call = {"id": "err_call_001", "name": "always_fails", "args": {"msg": "go"}}
    state: AgentState = {
        "messages": [AIMessage(content="", tool_calls=[tool_call])],
        "steps": 1,
        "logs": [],
    }
    definition = make_definition(tools=["always_fails"])
    _, tool_node = build_nodes(
        llm=AsyncMock(), tools={"always_fails": always_fails}, definition=definition
    )
    result = await tool_node(state)
    obs = result["messages"][0].content
    assert obs.startswith("error:")
    assert "intentional failure" in obs


async def test_error_observation_is_tool_message():
    """RUNTIME-03: error observation is wrapped in a ToolMessage with correct tool_call_id."""
    from langchain_core.messages import ToolMessage

    @lc_tool
    async def kaboom(x: int) -> str:
        """Explodes."""
        raise ValueError("kaboom")

    tool_call = {"id": "err_call_002", "name": "kaboom", "args": {"x": 0}}
    state: AgentState = {
        "messages": [AIMessage(content="", tool_calls=[tool_call])],
        "steps": 1,
        "logs": [],
    }
    definition = make_definition(tools=["kaboom"])
    _, tool_node = build_nodes(
        llm=AsyncMock(), tools={"kaboom": kaboom}, definition=definition
    )
    result = await tool_node(state)
    msg = result["messages"][0]
    assert isinstance(msg, ToolMessage)
    assert msg.tool_call_id == "err_call_002"
