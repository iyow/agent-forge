# tests/factory/test_factory.py
"""Tests for AgentFactory.build() — covers CONFIG-01, CONFIG-02, RUNTIME-01 via factory path."""
import os
import tempfile
import pytest
from unittest.mock import AsyncMock, MagicMock
from langchain_core.messages import AIMessage, HumanMessage

from eeagentforge.factory import AgentFactory
from eeagentforge.runtime.agent import AgentRuntime
from eeagentforge.runtime.state import StepLog


@pytest.fixture(autouse=True)
def dummy_api_keys(monkeypatch):
    if not os.environ.get("OPENAI_API_KEY"):
        monkeypatch.setenv("OPENAI_API_KEY", "sk-fake-for-testing")
    if not os.environ.get("ANTHROPIC_API_KEY"):
        monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-fake-for-testing")


@pytest.fixture
def stub_llm():
    mock = AsyncMock()
    mock.ainvoke.return_value = AIMessage(content="Factory answer", tool_calls=[])
    mock.bind_tools = MagicMock(return_value=mock)
    return mock


@pytest.fixture
def bad_yaml_path(tmp_path):
    """YAML file with invalid schema (missing required 'model' field)."""
    f = tmp_path / "bad_agent.yaml"
    f.write_text("agent_id: bad\nname: Bad Agent\n# no model field\n")
    return str(f)


def test_build_echo_agent(stub_llm):
    """AgentFactory.build() with valid YAML returns an AgentRuntime — CONFIG-01."""
    from langgraph.checkpoint.memory import MemorySaver
    runtime = AgentFactory.build(
        "agents/echo_agent.yaml",
        llm=stub_llm,
        checkpointer=MemorySaver(),
    )
    assert isinstance(runtime, AgentRuntime)


def test_build_missing_yaml():
    """AgentFactory.build() with nonexistent path raises FileNotFoundError or ValueError — CONFIG-02."""
    with pytest.raises((FileNotFoundError, ValueError)):
        AgentFactory.build("agents/does_not_exist_xyz.yaml")


def test_build_invalid_schema(bad_yaml_path):
    """AgentFactory.build() with invalid YAML schema raises ValueError with readable message — CONFIG-02."""
    with pytest.raises(ValueError) as exc_info:
        AgentFactory.build(bad_yaml_path)
    assert len(str(exc_info.value)) > 0  # message must be non-empty


@pytest.mark.asyncio
async def test_arun_returns_three_tuple(stub_llm):
    """Factory-built runtime.arun() returns (str, list[StepLog], str) 3-tuple — RUNTIME-01."""
    from langgraph.checkpoint.memory import MemorySaver
    runtime = AgentFactory.build(
        "agents/echo_agent.yaml",
        llm=stub_llm,
        checkpointer=MemorySaver(),
    )
    result = await runtime.arun([HumanMessage(content="hello")])
    assert len(result) == 3
    answer, logs, session_id = result
    assert isinstance(answer, str)
    assert isinstance(logs, list)
    assert isinstance(session_id, str) and len(session_id) > 0


# ---------------------------------------------------------------------------
# Phase 6: build_from_definition() tests (RED until Plan 02 adds the method)
# ---------------------------------------------------------------------------

def test_build_from_definition_returns_agent_runtime(stub_llm):
    """AgentFactory.build_from_definition() returns AgentRuntime from a loaded definition."""
    from eeagentforge.config.models import AgentDefinition
    definition = AgentDefinition(
        agent_id="test-def-agent",
        name="Test Def Agent",
        model="anthropic/claude-haiku-3",
        system_prompt="You are a test agent.",
    )
    runtime = AgentFactory.build_from_definition(definition, llm=stub_llm)
    assert isinstance(runtime, AgentRuntime)
    assert runtime._definition.agent_id == "test-def-agent"


def test_build_from_definition_no_llm_returns_agent_runtime():
    """AgentFactory.build_from_definition() works without llm override (production path)."""
    from eeagentforge.config.models import AgentDefinition
    definition = AgentDefinition(
        agent_id="test-nollm-agent",
        model="anthropic/claude-haiku-3",
        system_prompt="hi",
    )
    # Should not raise — just creates the runtime object
    runtime = AgentFactory.build_from_definition(definition)
    assert isinstance(runtime, AgentRuntime)
