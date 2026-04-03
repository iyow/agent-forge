# tests/memory/test_memory_search.py
"""Tests for MEMORY-02 (persistent recall) and MEMORY-03 (top_k limit).

RED STATE: These tests import from eeagentforge.memory.manager which does not
exist yet. They will fail with ImportError until Plan 04-02 creates the module.
"""
import pytest
from unittest.mock import AsyncMock, MagicMock
from langchain_core.messages import AIMessage, HumanMessage

from eeagentforge.memory.manager import TOP_K, get_memory  # RED: ImportError expected
from eeagentforge.runtime.nodes import build_nodes
from eeagentforge.runtime.state import AgentState

from .conftest import make_persistent_definition


@pytest.fixture
def stub_llm_with_final() -> AsyncMock:
    """Stub LLM that returns a final answer (no tool_calls)."""
    mock = AsyncMock()
    mock.ainvoke.return_value = AIMessage(content="Final answer: noted.", tool_calls=[])
    mock.bind_tools = MagicMock(return_value=mock)
    return mock


async def test_persistent_recall(mock_memory: AsyncMock, stub_llm_with_final: AsyncMock) -> None:
    """MEMORY-02: reason_node calls memory.search and injects results as SystemMessage.

    Verifies that when memory is provided and returns results, the LLM receives
    a message list that includes a SystemMessage with 'Relevant memories:' prefix.
    """
    definition = make_persistent_definition(agent_id="agent-recall-test")
    reason_node, _ = build_nodes(
        llm=stub_llm_with_final,
        tools={},
        definition=definition,
        memory=mock_memory,  # Phase 4 adds this param
    )
    state: AgentState = {
        "messages": [HumanMessage(content="What do you know about me?")],
        "steps": 0,
        "logs": [],
    }
    result = await reason_node(state)

    # memory.search was called with the user message as query
    mock_memory.search.assert_called_once()
    call_kwargs = mock_memory.search.call_args.kwargs
    assert call_kwargs["agent_id"] == "agent-recall-test"

    # LLM was called with a messages list that includes memory content
    llm_call_messages = stub_llm_with_final.ainvoke.call_args[0][0]
    full_content = " ".join(
        getattr(m, "content", "") for m in llm_call_messages if getattr(m, "content", "")
    )
    assert "Relevant memories:" in full_content
    assert "User prefers Python." in full_content


async def test_top_k_limit(mock_memory: AsyncMock, stub_llm_with_final: AsyncMock) -> None:
    """MEMORY-03: reason_node calls memory.search with limit=TOP_K (per D-07, D-08)."""
    assert TOP_K == 5  # verify constant value

    definition = make_persistent_definition(agent_id="agent-topk-test")
    reason_node, _ = build_nodes(
        llm=stub_llm_with_final,
        tools={},
        definition=definition,
        memory=mock_memory,
    )
    state: AgentState = {
        "messages": [HumanMessage(content="Hello")],
        "steps": 0,
        "logs": [],
    }
    await reason_node(state)

    call_kwargs = mock_memory.search.call_args.kwargs
    assert call_kwargs.get("limit") == TOP_K, (
        f"Expected limit={TOP_K} but got {call_kwargs.get('limit')}"
    )


async def test_no_memories_no_injection(stub_llm_with_final: AsyncMock) -> None:
    """MEMORY-03 (edge case): when search returns empty results, no SystemMessage is injected."""
    empty_memory = AsyncMock()
    empty_memory.search.return_value = {"results": []}
    empty_memory.add.return_value = {"results": []}

    definition = make_persistent_definition(agent_id="agent-empty-test")
    reason_node, _ = build_nodes(
        llm=stub_llm_with_final,
        tools={},
        definition=definition,
        memory=empty_memory,
    )
    state: AgentState = {
        "messages": [HumanMessage(content="Hello")],
        "steps": 0,
        "logs": [],
    }
    await reason_node(state)

    llm_call_messages = stub_llm_with_final.ainvoke.call_args[0][0]
    full_content = " ".join(
        getattr(m, "content", "") for m in llm_call_messages if getattr(m, "content", "")
    )
    # D-12: no memories returned -> no "Relevant memories:" block injected
    assert "Relevant memories:" not in full_content
