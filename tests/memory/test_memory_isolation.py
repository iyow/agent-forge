# tests/memory/test_memory_isolation.py
"""Tests for MEMORY-04: agent_id isolation — different agents never share memories.

RED STATE: Imports from eeagentforge.memory.manager (does not exist yet).
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, call
from langchain_core.messages import AIMessage, HumanMessage

from eeagentforge.memory.manager import get_memory  # RED: ImportError expected
from eeagentforge.runtime.nodes import build_nodes
from eeagentforge.runtime.state import AgentState

from .conftest import make_persistent_definition


@pytest.fixture
def stub_llm() -> AsyncMock:
    mock = AsyncMock()
    mock.ainvoke.return_value = AIMessage(content="Answer.", tool_calls=[])
    mock.bind_tools = MagicMock(return_value=mock)
    return mock


async def test_agents_isolated(stub_llm: AsyncMock) -> None:
    """MEMORY-04: Each agent's memory.search uses only its own agent_id.

    Two reason_nodes with different agent_ids must each call memory.search
    with their own agent_id — never with the other agent's id.
    """
    mock_mem_a = AsyncMock()
    mock_mem_a.search.return_value = {"results": [{"id": "a-1", "memory": "Agent A fact.", "score": 0.9}]}
    mock_mem_a.add.return_value = {"results": []}

    mock_mem_b = AsyncMock()
    mock_mem_b.search.return_value = {"results": [{"id": "b-1", "memory": "Agent B fact.", "score": 0.9}]}
    mock_mem_b.add.return_value = {"results": []}

    def_a = make_persistent_definition(agent_id="agent-alpha")
    def_b = make_persistent_definition(agent_id="agent-beta")

    stub_llm_a = AsyncMock()
    stub_llm_a.ainvoke.return_value = AIMessage(content="A answer.", tool_calls=[])
    stub_llm_a.bind_tools = MagicMock(return_value=stub_llm_a)

    stub_llm_b = AsyncMock()
    stub_llm_b.ainvoke.return_value = AIMessage(content="B answer.", tool_calls=[])
    stub_llm_b.bind_tools = MagicMock(return_value=stub_llm_b)

    reason_a, _ = build_nodes(llm=stub_llm_a, tools={}, definition=def_a, memory=mock_mem_a)
    reason_b, _ = build_nodes(llm=stub_llm_b, tools={}, definition=def_b, memory=mock_mem_b)

    state_a: AgentState = {
        "messages": [HumanMessage(content="Tell me about agent alpha.")],
        "steps": 0,
        "logs": [],
    }
    state_b: AgentState = {
        "messages": [HumanMessage(content="Tell me about agent beta.")],
        "steps": 0,
        "logs": [],
    }

    await reason_a(state_a)
    await reason_b(state_b)

    # Agent A's memory was only ever called with agent_id="agent-alpha"
    for search_call in mock_mem_a.search.call_args_list:
        assert search_call.kwargs.get("agent_id") == "agent-alpha", (
            f"agent-alpha memory called with wrong agent_id: {search_call}"
        )

    # Agent B's memory was only ever called with agent_id="agent-beta"
    for search_call in mock_mem_b.search.call_args_list:
        assert search_call.kwargs.get("agent_id") == "agent-beta", (
            f"agent-beta memory called with wrong agent_id: {search_call}"
        )

    # Verify the cross-contamination guard: B's memory was not used by A and vice versa
    assert mock_mem_b.search.call_count >= 1
    assert mock_mem_a.search.call_count >= 1
