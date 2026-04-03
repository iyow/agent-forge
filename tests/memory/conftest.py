# tests/memory/conftest.py
"""Fixtures for memory tests.

Provides:
- mock_memory: AsyncMock stub for AsyncMemory (patches search and add)
- make_persistent_definition: builds a minimal persistent-strategy AgentDefinition
- dummy_api_keys: autouse fixture setting placeholder env vars (mirrors runtime conftest)
"""
import os
import pytest
from unittest.mock import AsyncMock

from eeagentforge.config.models import AgentDefinition, MemoryConfig


@pytest.fixture(autouse=True)
def dummy_api_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    if not os.environ.get("OPENAI_API_KEY"):
        monkeypatch.setenv("OPENAI_API_KEY", "sk-fake-for-testing")
    if not os.environ.get("ANTHROPIC_API_KEY"):
        monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-fake-for-testing")


@pytest.fixture
def mock_memory() -> AsyncMock:
    """AsyncMemory stub — avoids real mem0 calls in unit tests."""
    m = AsyncMock()
    m.search.return_value = {
        "results": [
            {"id": "mem-1", "memory": "User prefers Python.", "score": 0.9},
            {"id": "mem-2", "memory": "User is building a framework.", "score": 0.8},
        ]
    }
    m.add.return_value = {"results": [{"id": "mem-3", "event": "ADD"}]}
    return m


def make_persistent_definition(
    agent_id: str = "test-agent",
    model: str = "anthropic/claude-opus-4-6",
    max_steps: int = 5,
) -> AgentDefinition:
    """Build an AgentDefinition with memory.strategy='persistent' and qdrant vector store."""
    return AgentDefinition(
        model=model,
        agent_id=agent_id,
        max_steps=max_steps,
        memory=MemoryConfig(strategy="persistent", vector_store="qdrant"),
    )
