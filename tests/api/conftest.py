"""Test fixtures for Phase 6 API tests.

Fixtures:
  async_client: httpx.AsyncClient wired to the FastAPI app via ASGI transport.
                Lifespan is disabled (no real agents_dir scan at test time).
  stub_runtime: AsyncMock replacing AgentRuntime.astream() so tests never call real LLM.

Pattern from 06-RESEARCH.md §Pattern 7.
pytest-asyncio asyncio_mode = "auto" — no @pytest.mark.asyncio needed.
"""
from __future__ import annotations

import pytest
import httpx
from httpx import ASGITransport
from unittest.mock import AsyncMock, MagicMock, patch

from eeagentforge.api.main import app
from eeagentforge.factory.agent_registry import AgentRegistry


@pytest.fixture
def fresh_registry():
    """Isolated AgentRegistry — avoids singleton state bleed between tests."""
    return AgentRegistry()


@pytest.fixture
async def async_client():
    """httpx.AsyncClient with ASGI transport — no lifespan side effects in tests.

    Uses ASGITransport (httpx >= 0.20 API) instead of deprecated app= kwarg.
    """
    async with httpx.AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        yield client


@pytest.fixture
def stub_astream():
    """Patch AgentRuntime so astream() yields one StepLog then stops.

    Used by test_chat_returns_response and test_chat_sse_streams.
    The fixture patches at the class level so any AgentRuntime instance is stubbed.

    Also registers echo-agent in the module-level registry singleton so that
    registry.get("echo-agent") succeeds in the chat endpoint. The agent is
    removed after the test to avoid state bleed between tests.
    """
    from datetime import datetime, timezone
    from eeagentforge.runtime.state import StepLog
    from eeagentforge.config.models import AgentDefinition
    from eeagentforge.factory import registry

    fake_step = StepLog(
        step=1,
        reasoning="Echo: hello",
        tool_name=None,
        tool_input=None,
        observation=None,
        timestamp=datetime(2026, 4, 2, 0, 0, 0, tzinfo=timezone.utc),
        duration_ms=10.0,
    )

    async def _fake_astream(self, messages, session_id=None):
        yield fake_step

    # Register echo-agent so registry.get("echo-agent") succeeds in chat route
    echo_yaml = (
        'agent_id: echo-agent\n'
        'name: Echo Agent\n'
        'model: anthropic/claude-opus-4-6\n'
        'system_prompt: You are a test agent.\n'
    )
    echo_definition = AgentDefinition.from_yaml_string(echo_yaml)
    registry._agents["echo-agent"] = echo_definition

    with patch(
        "eeagentforge.runtime.agent.AgentRuntime.astream",
        _fake_astream,
    ):
        yield fake_step

    # Cleanup: remove echo-agent from registry to avoid state bleed
    registry._agents.pop("echo-agent", None)
