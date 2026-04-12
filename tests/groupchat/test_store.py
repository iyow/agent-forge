"""Tests for GroupChatStore — SQLite CRUD operations."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from eeagentforge.groupchat.models import (
    GroupChat,
    GroupMember,
    GroupMessage,
    ReceiveStrategy,
    VisibilityStrategy,
)


def _make_group(group_id: str = "g1", name: str = "Test Group") -> GroupChat:
    return GroupChat(
        group_id=group_id,
        name=name,
        members=[
            GroupMember(agent_id="agent-a", priority=1),
            GroupMember(
                agent_id="agent-b",
                receive_strategy=ReceiveStrategy.KEYWORD,
                keywords=["hello", "world"],
                priority=0,
            ),
        ],
        dispatch_mode="parallel",
        max_rounds=5,
        max_agent_depth=3,
        current_round=0,
        created_at=datetime(2024, 1, 1, tzinfo=timezone.utc),
    )


def _make_message(
    group_id: str = "g1",
    msg_id: str = "m1",
    content: str = "Hello",
    ts: str = "2024-01-01T00:00:00+00:00",
) -> GroupMessage:
    return GroupMessage(
        id=msg_id,
        group_id=group_id,
        sender_type="user",
        sender_id="user-1",
        content=content,
        mentions=["agent-a"],
        timestamp=datetime.fromisoformat(ts),
        metadata={"key": "value"},
    )


# ---------------------------------------------------------------------------
# Group CRUD
# ---------------------------------------------------------------------------


async def test_create_and_get_group(store):
    group = _make_group()
    await store.create_group(group)

    result = await store.get_group("g1")
    assert result is not None
    assert result.group_id == "g1"
    assert result.name == "Test Group"
    assert result.dispatch_mode == "parallel"
    assert result.max_rounds == 5
    assert result.max_agent_depth == 3
    assert result.current_round == 0
    # Members should be sorted by priority (ascending)
    assert len(result.members) == 2
    assert result.members[0].agent_id == "agent-b"  # priority=0
    assert result.members[1].agent_id == "agent-a"  # priority=1
    # Keywords should round-trip correctly
    assert result.members[0].keywords == ["hello", "world"]


async def test_get_nonexistent_group_returns_none(store):
    result = await store.get_group("nonexistent")
    assert result is None


async def test_list_groups_newest_first(store):
    g1 = _make_group("g1", "First")
    g2 = _make_group("g2", "Second")
    g2.created_at = datetime(2024, 2, 1, tzinfo=timezone.utc)

    await store.create_group(g1)
    await store.create_group(g2)

    groups = await store.list_groups()
    assert len(groups) == 2
    # Newest first (g2 created_at is later)
    assert groups[0].group_id == "g2"
    assert groups[1].group_id == "g1"


async def test_delete_group(store):
    await store.create_group(_make_group())
    await store.delete_group("g1")
    assert await store.get_group("g1") is None


async def test_delete_cascades_members_and_messages(store):
    await store.create_group(_make_group())
    await store.add_message(_make_message())

    await store.delete_group("g1")

    # get_group returns None (group gone)
    assert await store.get_group("g1") is None
    # Messages also gone
    msgs = await store.get_messages("g1")
    assert msgs == []


# ---------------------------------------------------------------------------
# Member CRUD
# ---------------------------------------------------------------------------


async def test_add_member(store):
    await store.create_group(_make_group())
    new_member = GroupMember(agent_id="agent-c", priority=5)
    await store.add_member("g1", new_member)

    result = await store.get_group("g1")
    assert result is not None
    agent_ids = [m.agent_id for m in result.members]
    assert "agent-c" in agent_ids


async def test_update_member(store):
    await store.create_group(_make_group())
    await store.update_member("g1", "agent-a", receive_strategy="mention_only")

    result = await store.get_group("g1")
    assert result is not None
    member_a = next(m for m in result.members if m.agent_id == "agent-a")
    assert member_a.receive_strategy == ReceiveStrategy.MENTION_ONLY


async def test_remove_member(store):
    await store.create_group(_make_group())
    await store.remove_member("g1", "agent-a")

    result = await store.get_group("g1")
    assert result is not None
    agent_ids = [m.agent_id for m in result.members]
    assert "agent-a" not in agent_ids
    assert "agent-b" in agent_ids


# ---------------------------------------------------------------------------
# Message CRUD
# ---------------------------------------------------------------------------


async def test_add_and_get_messages(store):
    await store.create_group(_make_group())
    msg = _make_message()
    await store.add_message(msg)

    messages = await store.get_messages("g1")
    assert len(messages) == 1
    m = messages[0]
    assert m.id == "m1"
    assert m.content == "Hello"
    assert m.mentions == ["agent-a"]
    assert m.metadata == {"key": "value"}
    assert m.sender_type == "user"


async def test_messages_ordered_by_timestamp(store):
    await store.create_group(_make_group())
    await store.add_message(_make_message(msg_id="m1", ts="2024-01-01T00:00:00+00:00"))
    await store.add_message(_make_message(msg_id="m2", ts="2024-01-03T00:00:00+00:00"))
    await store.add_message(_make_message(msg_id="m3", ts="2024-01-02T00:00:00+00:00"))

    messages = await store.get_messages("g1")
    assert [m.id for m in messages] == ["m1", "m3", "m2"]


# ---------------------------------------------------------------------------
# Round management
# ---------------------------------------------------------------------------


async def test_increment_round(store):
    await store.create_group(_make_group())
    await store.increment_round("g1")
    await store.increment_round("g1")

    result = await store.get_group("g1")
    assert result is not None
    assert result.current_round == 2
    assert result.updated_at is not None
