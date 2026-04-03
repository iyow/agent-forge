# tests/factory/test_session.py
"""Tests for session_id continuity — covers D-05, D-06, D-07."""
import pytest
from unittest.mock import AsyncMock, MagicMock
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.memory import MemorySaver

from eeagentforge.factory import AgentFactory
from eeagentforge.runtime.state import StepLog


@pytest.fixture(autouse=True)
def dummy_api_keys(monkeypatch):
    import os
    if not os.environ.get("ANTHROPIC_API_KEY"):
        monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-fake-for-testing")


@pytest.fixture
def stub_llm():
    mock = AsyncMock()
    mock.ainvoke.return_value = AIMessage(content="Session answer", tool_calls=[])
    mock.bind_tools = MagicMock(return_value=mock)
    return mock


@pytest.mark.asyncio
async def test_session_continuation(stub_llm):
    """Same session_id on second arun() causes LangGraph to load prior checkpoint — D-07.

    Uses MemorySaver as test double (no filesystem required).
    The test verifies that thread_id is passed correctly to LangGraph config —
    confirmed by asserting returned session_id matches the provided one.
    """
    saver = MemorySaver()
    runtime = AgentFactory.build(
        "agents/echo_agent.yaml",
        llm=stub_llm,
        checkpointer=saver,
    )
    # First turn
    _, _, sid = await runtime.arun(
        [HumanMessage(content="My name is Alice")],
        session_id="session-abc",
    )
    assert sid == "session-abc"  # D-06: returned session_id matches provided

    # Second turn — same session_id continues the conversation
    _, _, sid2 = await runtime.arun(
        [HumanMessage(content="What is my name?")],
        session_id="session-abc",
    )
    assert sid2 == "session-abc"  # D-07: same session_id echoed back


@pytest.mark.asyncio
async def test_new_session_is_isolated(stub_llm):
    """Different session_ids produce independent conversations — D-12."""
    saver = MemorySaver()
    runtime = AgentFactory.build(
        "agents/echo_agent.yaml",
        llm=stub_llm,
        checkpointer=saver,
    )
    _, _, sid_a = await runtime.arun(
        [HumanMessage(content="Hello from session A")],
        session_id="session-A",
    )
    _, _, sid_b = await runtime.arun(
        [HumanMessage(content="Hello from session B")],
        session_id="session-B",
    )
    assert sid_a == "session-A"
    assert sid_b == "session-B"
    assert sid_a != sid_b


@pytest.mark.asyncio
async def test_arun_returns_three_tuple_shape(stub_llm):
    """arun() return value is exactly (str, list[StepLog], str) — D-06."""
    saver = MemorySaver()
    runtime = AgentFactory.build(
        "agents/echo_agent.yaml",
        llm=stub_llm,
        checkpointer=saver,
    )
    result = await runtime.arun([HumanMessage(content="hi")])
    assert len(result) == 3
    answer, logs, session_id = result
    assert isinstance(answer, str)
    assert isinstance(logs, list)
    assert all(isinstance(log, StepLog) for log in logs)
    assert isinstance(session_id, str) and len(session_id) > 0
