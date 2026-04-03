# tests/runtime/conftest.py
"""Shared fixtures for runtime tests.

Provides:
- make_definition: builds a minimal AgentDefinition for testing
- stub_llm: an AsyncMock that returns a configurable AIMessage
- make_llm_result: helper to build ChatResult from content + tool_calls
- dummy_api_keys: autouse fixture setting placeholder env vars (same pattern as tests/providers/conftest.py)
"""
import os
import pytest
from unittest.mock import AsyncMock, MagicMock
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from eeagentforge.config.models import AgentDefinition


@pytest.fixture(autouse=True)
def dummy_api_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    """Set placeholder API keys so providers construct without real keys."""
    if not os.environ.get("OPENAI_API_KEY"):
        monkeypatch.setenv("OPENAI_API_KEY", "sk-fake-for-testing")
    if not os.environ.get("ANTHROPIC_API_KEY"):
        monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-fake-for-testing")


def make_definition(
    *,
    model: str = "anthropic/claude-opus-4-6",
    tools: list[str] | None = None,
    max_steps: int = 5,
    system_prompt: str = "You are a test agent.",
) -> AgentDefinition:
    """Build a minimal AgentDefinition for use in runtime tests."""
    return AgentDefinition(
        model=model,
        tools=tools or [],
        max_steps=max_steps,
        system_prompt=system_prompt,
    )


def make_llm_result(content: str, tool_calls: list | None = None) -> ChatResult:
    """Build a ChatResult wrapping an AIMessage — used to patch _generate in tests."""
    msg = AIMessage(content=content, tool_calls=tool_calls or [])
    return ChatResult(generations=[ChatGeneration(message=msg)])


@pytest.fixture
def stub_llm() -> AsyncMock:
    """Async stub LLM that returns 'Final answer: stub' by default.

    Override .ainvoke.return_value in individual tests.
    """
    mock = AsyncMock()
    mock.ainvoke.return_value = AIMessage(content="Final answer: stub", tool_calls=[])
    mock.bind_tools = MagicMock(return_value=mock)  # bind_tools is synchronous on BaseChatModel
    return mock


@pytest.fixture
def human_message() -> HumanMessage:
    return HumanMessage(content="Hello, agent.")
