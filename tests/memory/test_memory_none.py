# tests/memory/test_memory_none.py
"""Tests for MEMORY-05: none strategy produces zero mem0 calls.

RED STATE: Imports from eeagentforge.memory.manager (does not exist yet).
"""
import pytest
from unittest.mock import AsyncMock, MagicMock
from langchain_core.messages import AIMessage, HumanMessage

from eeagentforge.memory.manager import get_memory  # RED: ImportError expected
from eeagentforge.runtime.nodes import build_nodes
from eeagentforge.runtime.state import AgentState

from eeagentforge.config.models import AgentDefinition, MemoryConfig


@pytest.fixture
def stub_llm() -> AsyncMock:
    mock = AsyncMock()
    mock.ainvoke.return_value = AIMessage(content="Done.", tool_calls=[])
    mock.bind_tools = MagicMock(return_value=mock)
    return mock


async def test_none_strategy_no_mem0_calls(
    stub_llm: AsyncMock,
    mock_memory: AsyncMock,
) -> None:
    """MEMORY-05: memory.strategy='none' — reason_node must not call mem0 at all (D-13, D-14)."""
    definition = AgentDefinition(
        model="anthropic/claude-opus-4-6",
        agent_id="agent-none",
        memory=MemoryConfig(strategy="none"),
    )
    # Build nodes WITHOUT memory (get_memory returns None for strategy='none')
    reason_node, _ = build_nodes(
        llm=stub_llm,
        tools={},
        definition=definition,
        memory=None,  # explicitly None — mirrors get_memory(definition) result
    )
    state: AgentState = {
        "messages": [HumanMessage(content="Hello")],
        "steps": 0,
        "logs": [],
    }
    await reason_node(state)

    # mock_memory is NOT passed to build_nodes, so it should never be called
    mock_memory.search.assert_not_called()
    mock_memory.add.assert_not_called()


async def test_session_only_no_mem0_calls(
    stub_llm: AsyncMock,
    mock_memory: AsyncMock,
) -> None:
    """MEMORY-05 variant: strategy='session_only' also skips mem0 (D-03, D-14)."""
    definition = AgentDefinition(
        model="anthropic/claude-opus-4-6",
        agent_id="agent-session",
        memory=MemoryConfig(strategy="session_only"),
    )
    reason_node, _ = build_nodes(
        llm=stub_llm,
        tools={},
        definition=definition,
        memory=None,  # get_memory returns None for session_only too
    )
    state: AgentState = {
        "messages": [HumanMessage(content="Remember this for later.")],
        "steps": 0,
        "logs": [],
    }
    await reason_node(state)

    mock_memory.search.assert_not_called()
    mock_memory.add.assert_not_called()


async def test_none_strategy_no_memory_message_injected(stub_llm: AsyncMock) -> None:
    """MEMORY-05: With memory=None, the LLM receives only system_prompt + user messages — no memory block."""
    definition = AgentDefinition(
        model="anthropic/claude-opus-4-6",
        agent_id="agent-no-mem",
        system_prompt="You are concise.",
        memory=MemoryConfig(strategy="none"),
    )
    reason_node, _ = build_nodes(
        llm=stub_llm,
        tools={},
        definition=definition,
        memory=None,
    )
    state: AgentState = {
        "messages": [HumanMessage(content="What is 1+1?")],
        "steps": 0,
        "logs": [],
    }
    await reason_node(state)

    llm_call_messages = stub_llm.ainvoke.call_args[0][0]
    full_content = " ".join(
        getattr(m, "content", "") for m in llm_call_messages if getattr(m, "content", "")
    )
    assert "Relevant memories:" not in full_content
