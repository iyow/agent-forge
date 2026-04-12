"""Unit tests for groupchat data models."""
from __future__ import annotations

from datetime import datetime

import pytest
from pydantic import ValidationError

from eeagentforge.groupchat.models import (
    GroupChat,
    GroupMember,
    GroupMessage,
    ReceiveStrategy,
    VisibilityStrategy,
)


# ---------------------------------------------------------------------------
# ReceiveStrategy
# ---------------------------------------------------------------------------

class TestReceiveStrategy:
    def test_enum_values(self) -> None:
        assert ReceiveStrategy.ALL == "all"
        assert ReceiveStrategy.MENTION_ONLY == "mention_only"
        assert ReceiveStrategy.KEYWORD == "keyword"
        assert ReceiveStrategy.NONE == "none"

    def test_string_construction(self) -> None:
        assert ReceiveStrategy("all") is ReceiveStrategy.ALL
        assert ReceiveStrategy("mention_only") is ReceiveStrategy.MENTION_ONLY
        assert ReceiveStrategy("keyword") is ReceiveStrategy.KEYWORD
        assert ReceiveStrategy("none") is ReceiveStrategy.NONE

    def test_invalid_value_raises(self) -> None:
        with pytest.raises(ValueError):
            ReceiveStrategy("invalid")


# ---------------------------------------------------------------------------
# VisibilityStrategy
# ---------------------------------------------------------------------------

class TestVisibilityStrategy:
    def test_enum_values(self) -> None:
        assert VisibilityStrategy.FULL == "full"
        assert VisibilityStrategy.RECEIVED_ONLY == "received_only"
        assert VisibilityStrategy.SUMMARY == "summary"

    def test_summary_exists(self) -> None:
        # Phase 2 placeholder — must exist even if MVP falls back to RECEIVED_ONLY
        assert hasattr(VisibilityStrategy, "SUMMARY")

    def test_string_construction(self) -> None:
        assert VisibilityStrategy("full") is VisibilityStrategy.FULL
        assert VisibilityStrategy("received_only") is VisibilityStrategy.RECEIVED_ONLY
        assert VisibilityStrategy("summary") is VisibilityStrategy.SUMMARY


# ---------------------------------------------------------------------------
# GroupMember
# ---------------------------------------------------------------------------

class TestGroupMember:
    def test_required_field_only(self) -> None:
        member = GroupMember(agent_id="agent-1")
        assert member.agent_id == "agent-1"

    def test_defaults(self) -> None:
        member = GroupMember(agent_id="agent-1")
        assert member.receive_strategy is ReceiveStrategy.ALL
        assert member.visibility is VisibilityStrategy.FULL
        assert member.keywords == []
        assert member.priority == 0
        assert member.depends_on == []

    def test_full_config(self) -> None:
        member = GroupMember(
            agent_id="agent-2",
            receive_strategy=ReceiveStrategy.KEYWORD,
            visibility=VisibilityStrategy.RECEIVED_ONLY,
            keywords=["urgent", "review"],
            priority=5,
            depends_on=["agent-1"],
        )
        assert member.agent_id == "agent-2"
        assert member.receive_strategy is ReceiveStrategy.KEYWORD
        assert member.visibility is VisibilityStrategy.RECEIVED_ONLY
        assert member.keywords == ["urgent", "review"]
        assert member.priority == 5
        assert member.depends_on == ["agent-1"]

    def test_string_enum_coercion(self) -> None:
        member = GroupMember(
            agent_id="agent-3",
            receive_strategy="mention_only",  # type: ignore[arg-type]
            visibility="summary",  # type: ignore[arg-type]
        )
        assert member.receive_strategy is ReceiveStrategy.MENTION_ONLY
        assert member.visibility is VisibilityStrategy.SUMMARY

    def test_missing_agent_id_raises(self) -> None:
        with pytest.raises(ValidationError):
            GroupMember()  # type: ignore[call-arg]


# ---------------------------------------------------------------------------
# GroupMessage
# ---------------------------------------------------------------------------

NOW = datetime(2026, 4, 10, 12, 0, 0)


class TestGroupMessage:
    def _base(self, **kwargs: object) -> dict:
        base: dict = {
            "id": "msg-1",
            "group_id": "grp-1",
            "sender_type": "user",
            "sender_id": "user-42",
            "content": "Hello group",
            "timestamp": NOW,
        }
        base.update(kwargs)
        return base

    def test_required_fields(self) -> None:
        msg = GroupMessage(**self._base())  # type: ignore[arg-type]
        assert msg.id == "msg-1"
        assert msg.group_id == "grp-1"
        assert msg.sender_type == "user"
        assert msg.sender_id == "user-42"
        assert msg.content == "Hello group"
        assert msg.timestamp == NOW

    def test_optional_fields_default(self) -> None:
        msg = GroupMessage(**self._base())  # type: ignore[arg-type]
        assert msg.mentions == []
        assert msg.metadata == {}

    def test_optional_fields_populated(self) -> None:
        msg = GroupMessage(
            **self._base(mentions=["agent-1"], metadata={"priority": "high"})  # type: ignore[arg-type]
        )
        assert msg.mentions == ["agent-1"]
        assert msg.metadata == {"priority": "high"}

    def test_agent_sender_type(self) -> None:
        msg = GroupMessage(**self._base(sender_type="agent"))  # type: ignore[arg-type]
        assert msg.sender_type == "agent"

    def test_invalid_sender_type_raises(self) -> None:
        with pytest.raises(ValidationError):
            GroupMessage(**self._base(sender_type="bot"))  # type: ignore[arg-type]

    def test_missing_required_field_raises(self) -> None:
        data = self._base()
        del data["content"]
        with pytest.raises(ValidationError):
            GroupMessage(**data)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# GroupChat
# ---------------------------------------------------------------------------

class TestGroupChat:
    def _base_members(self) -> list[GroupMember]:
        return [GroupMember(agent_id="agent-1")]

    def _base(self, **kwargs: object) -> dict:
        base: dict = {
            "group_id": "grp-1",
            "name": "Test Group",
            "members": self._base_members(),
            "created_at": NOW,
        }
        base.update(kwargs)
        return base

    def test_required_fields(self) -> None:
        chat = GroupChat(**self._base())  # type: ignore[arg-type]
        assert chat.group_id == "grp-1"
        assert chat.name == "Test Group"
        assert len(chat.members) == 1
        assert chat.created_at == NOW

    def test_defaults(self) -> None:
        chat = GroupChat(**self._base())  # type: ignore[arg-type]
        assert chat.dispatch_mode == "parallel"
        assert chat.max_rounds == 10
        assert chat.max_agent_depth == 5
        assert chat.current_round == 0
        assert chat.updated_at is None

    def test_custom_dispatch_modes(self) -> None:
        for mode in ("parallel", "serial", "dependency"):
            chat = GroupChat(**self._base(dispatch_mode=mode))  # type: ignore[arg-type]
            assert chat.dispatch_mode == mode

    def test_invalid_dispatch_mode_raises(self) -> None:
        with pytest.raises(ValidationError):
            GroupChat(**self._base(dispatch_mode="unknown"))  # type: ignore[arg-type]

    def test_updated_at_can_be_set(self) -> None:
        later = datetime(2026, 4, 10, 13, 0, 0)
        chat = GroupChat(**self._base(updated_at=later))  # type: ignore[arg-type]
        assert chat.updated_at == later

    def test_members_list_preserved(self) -> None:
        members = [
            GroupMember(agent_id="agent-1", priority=1),
            GroupMember(agent_id="agent-2", priority=2),
        ]
        chat = GroupChat(**self._base(members=members))  # type: ignore[arg-type]
        assert len(chat.members) == 2
        assert chat.members[0].agent_id == "agent-1"
        assert chat.members[1].agent_id == "agent-2"
