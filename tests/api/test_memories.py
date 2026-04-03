"""Tests for UI-06 memory list/delete endpoints (Phase 7).

Tests run in RED state until memory routes are implemented (Task 2).
"""
from __future__ import annotations

import pytest
from unittest.mock import patch


async def test_list_memories_non_persistent(async_client, stub_astream):
    """GET /agents/{id}/memories returns [] for non-persistent agent (D-21)."""
    # echo-agent in stub_astream has default memory strategy (none)
    resp = await async_client.get("/agents/echo-agent/memories")
    assert resp.status_code == 200
    body = resp.json()
    assert isinstance(body, list)
    assert body == []


async def test_list_memories_agent_not_found(async_client):
    """GET /agents/unknown/memories returns 404 agent_not_found."""
    resp = await async_client.get("/agents/unknown-agent/memories")
    assert resp.status_code == 404
    body = resp.json()
    assert body["error"]["code"] == "agent_not_found"


async def test_delete_memory_agent_not_found(async_client):
    """DELETE /agents/unknown/memories/some-id returns 404 agent_not_found."""
    resp = await async_client.delete("/agents/unknown-agent/memories/mem-123")
    assert resp.status_code == 404
    body = resp.json()
    assert body["error"]["code"] == "agent_not_found"
