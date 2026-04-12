# tests/groupchat/test_integration.py
"""End-to-end integration tests for group chat with stubbed agents."""

import pytest
import json
from datetime import datetime, timezone
from unittest.mock import patch, AsyncMock

import httpx
from httpx._transports.asgi import ASGITransport

from eeagentforge.api.main import app
from eeagentforge.runtime.state import StepLog
from eeagentforge.config.models import AgentDefinition
from eeagentforge.factory import registry


def _fake_step(reasoning: str) -> StepLog:
    return StepLog(
        step=1,
        reasoning=reasoning,
        tool_name=None,
        timestamp=datetime.now(timezone.utc),
        duration_ms=5.0,
    )


@pytest.fixture
async def async_client():
    async with httpx.AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        yield client


@pytest.fixture
def register_stub_agents():
    """Register two stub agents in the registry."""
    yaml_a = (
        "agent_id: stub-a\nname: Stub A\n"
        "model: anthropic/claude-opus-4-6\nsystem_prompt: test\n"
    )
    yaml_b = (
        "agent_id: stub-b\nname: Stub B\n"
        "model: anthropic/claude-opus-4-6\nsystem_prompt: test\n"
    )
    def_a = AgentDefinition.from_yaml_string(yaml_a)
    def_b = AgentDefinition.from_yaml_string(yaml_b)
    registry._agents["stub-a"] = def_a
    registry._agents["stub-b"] = def_b
    yield
    registry._agents.pop("stub-a", None)
    registry._agents.pop("stub-b", None)


async def _fake_astream(self, messages, session_id=None):
    """Async generator stub that yields a single StepLog."""
    yield _fake_step("Hello from stub-a")


class TestGroupChatE2E:
    async def test_full_flow(self, async_client, register_stub_agents):
        # 1. Create group
        resp = await async_client.post(
            "/groups/",
            json={
                "name": "E2E Test",
                "members": [
                    {"agent_id": "stub-a"},
                    {"agent_id": "stub-b", "receive_strategy": "mention_only"},
                ],
                "dispatch_mode": "parallel",
            },
        )
        assert resp.status_code == 201
        group_id = resp.json()["group_id"]

        # 2. Verify group exists
        resp = await async_client.get(f"/groups/{group_id}")
        assert resp.status_code == 200
        assert resp.json()["name"] == "E2E Test"

        # 3. Send message — stub-a receives (ALL), stub-b skipped (mention_only, not @mentioned)
        with patch(
            "eeagentforge.runtime.agent.AgentRuntime.astream",
            _fake_astream,
        ):
            resp = await async_client.post(
                f"/groups/{group_id}/chat",
                json={"message": "hello everyone", "user_id": "tester"},
            )
            assert resp.status_code == 200
            assert "text/event-stream" in resp.headers.get("content-type", "")
            # Consume the full SSE stream so the orchestrator persists the agent reply
            _ = resp.content

        # 4. Verify messages persisted
        resp = await async_client.get(f"/groups/{group_id}/messages")
        assert resp.status_code == 200
        msgs = resp.json()
        assert len(msgs) >= 1  # at least the user message

        # 5. Delete group
        resp = await async_client.delete(f"/groups/{group_id}")
        assert resp.status_code == 200

        # 6. Verify deleted
        resp = await async_client.get(f"/groups/{group_id}")
        assert resp.status_code == 404
