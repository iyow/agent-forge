"""Tests for UI-05 session list/detail endpoints (Phase 7).

Tests run in RED state until sessions.py + routers are implemented (Task 2).
Follows existing tests/api/conftest.py ASGI transport pattern.
"""
from __future__ import annotations

import pytest


async def test_list_sessions_empty(async_client, stub_astream):
    """GET /agents/{id}/sessions returns 200 with [] when no sessions recorded."""
    resp = await async_client.get("/agents/echo-agent/sessions")
    assert resp.status_code == 200
    body = resp.json()
    assert isinstance(body, list)


async def test_list_sessions_after_chat(async_client, stub_astream):
    """After POST /chat, GET /sessions returns 1 session with correct shape."""
    chat_resp = await async_client.post(
        "/agents/echo-agent/chat",
        json={"message": "hello"}
    )
    assert chat_resp.status_code == 200
    resp = await async_client.get("/agents/echo-agent/sessions")
    assert resp.status_code == 200
    sessions = resp.json()
    assert isinstance(sessions, list)
    assert len(sessions) >= 1
    entry = sessions[0]
    assert "session_id" in entry
    assert "created_at" in entry
    assert "last_message_preview" in entry


async def test_sessions_agent_not_found(async_client):
    """GET /agents/unknown-agent/sessions returns 404 agent_not_found."""
    resp = await async_client.get("/agents/unknown-agent/sessions")
    assert resp.status_code == 404
    body = resp.json()
    assert body["error"]["code"] == "agent_not_found"


async def test_session_detail_not_found(async_client, stub_astream):
    """GET /agents/{id}/sessions/{sid} returns 200 [] for nonexistent session."""
    resp = await async_client.get("/agents/echo-agent/sessions/nonexistent-session-id")
    assert resp.status_code == 200
    body = resp.json()
    assert isinstance(body, list)
    assert body == []
