"""Phase 6 API tests — RED state (all fail until Plan 02/03 implement routes).

Tests cover API-01 through API-05. Tests use async_client fixture from conftest.py.
pytest-asyncio asyncio_mode = "auto" handles async test functions automatically.
"""
from __future__ import annotations

import json

import pytest

from eeagentforge.factory.agent_registry import AgentRegistry


# ---------------------------------------------------------------------------
# API-02: GET /agents returns agent list
# ---------------------------------------------------------------------------

async def test_list_agents(async_client):
    """GET /agents returns 200 with a JSON array (even if empty)."""
    response = await async_client.get("/agents/")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)


# ---------------------------------------------------------------------------
# API-02 + detail: GET /agents/{agent_id} returns single agent
# ---------------------------------------------------------------------------

async def test_get_agent_not_found(async_client):
    """GET /agents/nonexistent-agent returns 404 with error code agent_not_found."""
    response = await async_client.get("/agents/nonexistent-agent")
    assert response.status_code == 404
    body = response.json()
    assert body.get("error", {}).get("code") == "agent_not_found"


# ---------------------------------------------------------------------------
# API-03: POST /agents registers new agent
# ---------------------------------------------------------------------------

async def test_register_agent(async_client, tmp_path):
    """POST /agents with valid YAML returns 201 with AgentSummary-shaped response (API-03/UI-02 fix)."""
    yaml_content = (
        "agent_id: test-reg-agent\n"
        "name: Test Registration Agent\n"
        "model: anthropic/claude-haiku-3\n"
        "system_prompt: You are a test agent.\n"
    )
    response = await async_client.post(
        "/agents/",
        json={"yaml_content": yaml_content},
    )
    assert response.status_code == 201
    body = response.json()
    # Response must match AgentSummary shape (same as GET /agents/ list) — API-03/UI-02
    assert body.get("agent_id") == "test-reg-agent"
    assert body.get("name") == "Test Registration Agent"
    assert body.get("model") == "anthropic/claude-haiku-3"
    assert isinstance(body.get("tool_count"), int)
    assert body.get("memory_strategy") is not None


async def test_register_agent_duplicate_returns_409(async_client):
    """POST /agents with duplicate agent_id returns 409 Conflict."""
    yaml_content = (
        "agent_id: dup-agent\n"
        "name: Duplicate Agent\n"
        "model: anthropic/claude-haiku-3\n"
        "system_prompt: You are a duplicate.\n"
    )
    # First registration
    await async_client.post("/agents/", json={"yaml_content": yaml_content})
    # Second registration — should 409
    response = await async_client.post(
        "/agents/",
        json={"yaml_content": yaml_content},
    )
    assert response.status_code == 409
    body = response.json()
    assert body.get("error", {}).get("code") == "agent_already_exists"


async def test_register_agent_invalid_yaml_returns_422(async_client):
    """POST /agents with malformed YAML returns 422 with code invalid_yaml."""
    response = await async_client.post(
        "/agents/",
        json={"yaml_content": "}{invalid yaml{{"},
    )
    assert response.status_code == 422
    body = response.json()
    assert body.get("error", {}).get("code") in ("invalid_yaml", "validation_error")


# ---------------------------------------------------------------------------
# API-01 + API-04: POST /agents/{agent_id}/chat streams SSE
# ---------------------------------------------------------------------------

async def test_chat_returns_response(async_client, stub_astream):
    """POST /agents/{id}/chat returns 200 with text/event-stream content-type."""
    # stub_astream patches AgentRuntime.astream — no real LLM call
    response = await async_client.post(
        "/agents/echo-agent/chat",
        json={"message": "hello", "session_id": None},
    )
    assert response.status_code == 200
    assert "text/event-stream" in response.headers.get("content-type", "")


async def test_chat_sse_streams(async_client, stub_astream):
    """POST /agents/{id}/chat SSE stream contains at least a done event with session_id."""
    async with async_client.stream(
        "POST",
        "/agents/echo-agent/chat",
        json={"message": "hello", "session_id": None},
    ) as response:
        assert response.status_code == 200
        events = []
        async for line in response.aiter_lines():
            if line.startswith("event: "):
                events.append(line[7:].strip())
        assert "done" in events


async def test_chat_done_event_has_session_id(async_client, stub_astream):
    """The SSE done event payload contains a session_id field."""
    async with async_client.stream(
        "POST",
        "/agents/echo-agent/chat",
        json={"message": "hello", "session_id": None},
    ) as response:
        done_data = None
        last_event = None
        async for line in response.aiter_lines():
            if line.startswith("event: "):
                last_event = line[7:].strip()
            elif line.startswith("data: ") and last_event == "done":
                done_data = json.loads(line[6:])
        assert done_data is not None, "No done event received"
        assert "session_id" in done_data
        assert done_data["session_id"] is not None


async def test_chat_unknown_agent_returns_404(async_client):
    """POST /agents/unknown/chat returns 404 when agent is not registered."""
    response = await async_client.post(
        "/agents/unknown-agent-xyz/chat",
        json={"message": "hello"},
    )
    assert response.status_code == 404
    body = response.json()
    assert body.get("error", {}).get("code") == "agent_not_found"


# ---------------------------------------------------------------------------
# API-05: /docs returns OpenAPI documentation
# ---------------------------------------------------------------------------

async def test_docs_available(async_client):
    """GET /docs returns 200 and contains Swagger UI HTML."""
    response = await async_client.get("/docs")
    assert response.status_code == 200
    assert "swagger" in response.text.lower() or "openapi" in response.text.lower()
