# tests/api/test_groups.py
"""Tests for group chat REST API router (Task 6)."""
import pytest
import json
from unittest.mock import patch, AsyncMock

import httpx
from httpx._transports.asgi import ASGITransport

from eeagentforge.api.main import app


@pytest.fixture
async def async_client():
    async with httpx.AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        yield client


@pytest.fixture
async def _init_store():
    """Ensure group chat store is initialized for tests."""
    from eeagentforge.api.routers.groups import _get_store
    store = await _get_store()
    yield store


class TestCreateGroup:
    async def test_create_returns_201(self, async_client, _init_store):
        with patch("eeagentforge.api.routers.groups.registry") as mock_reg:
            mock_reg.get.return_value = True  # agent exists
            resp = await async_client.post(
                "/groups/",
                json={
                    "name": "Test Group",
                    "members": [
                        {"agent_id": "agent-a"},
                        {"agent_id": "agent-b"},
                    ],
                },
            )
        assert resp.status_code == 201
        body = resp.json()
        assert body["name"] == "Test Group"
        assert "group_id" in body

    async def test_create_validates_agent_exists(self, async_client, _init_store):
        with patch("eeagentforge.api.routers.groups.registry") as mock_reg:
            mock_reg.get.side_effect = KeyError("not found")
            resp = await async_client.post(
                "/groups/",
                json={
                    "name": "Bad Group",
                    "members": [{"agent_id": "nonexistent"}],
                },
            )
        assert resp.status_code == 404


class TestListGroups:
    async def test_list_empty(self, async_client, _init_store):
        resp = await async_client.get("/groups/")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)


class TestDeleteGroup:
    async def test_delete_nonexistent_returns_404(self, async_client, _init_store):
        resp = await async_client.delete("/groups/nonexistent")
        assert resp.status_code == 404
