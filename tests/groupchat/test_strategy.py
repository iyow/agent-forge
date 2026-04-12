"""Unit tests for groupchat strategy filter."""
from __future__ import annotations

from datetime import datetime

from eeagentforge.groupchat.models import (
    GroupMember,
    GroupMessage,
    ReceiveStrategy,
    VisibilityStrategy,
)
from eeagentforge.groupchat.strategy import build_context, should_receive

NOW = datetime(2026, 4, 10, 12, 0, 0)
_msg_counter = 0


def _msg(sender_id: str, content: str, mentions: list[str] | None = None) -> GroupMessage:
    global _msg_counter
    _msg_counter += 1
    return GroupMessage(
        id=f"msg-{_msg_counter}",
        group_id="grp-1",
        sender_type="agent",
        sender_id=sender_id,
        content=content,
        mentions=mentions or [],
        timestamp=NOW,
    )


# ---------------------------------------------------------------------------
# should_receive
# ---------------------------------------------------------------------------


class TestShouldReceive:
    def test_all_strategy_always_receives(self) -> None:
        member = GroupMember(agent_id="agent-1", receive_strategy=ReceiveStrategy.ALL)
        msg = _msg("agent-2", "hello")
        assert should_receive(member, msg) is True

    def test_mention_only_receives_when_mentioned(self) -> None:
        member = GroupMember(agent_id="agent-1", receive_strategy=ReceiveStrategy.MENTION_ONLY)
        msg = _msg("agent-2", "hi @agent-1", mentions=["agent-1"])
        assert should_receive(member, msg) is True

    def test_mention_only_skips_when_not_mentioned(self) -> None:
        member = GroupMember(agent_id="agent-1", receive_strategy=ReceiveStrategy.MENTION_ONLY)
        msg = _msg("agent-2", "hi @agent-3", mentions=["agent-3"])
        assert should_receive(member, msg) is False

    def test_mention_only_receives_on_at_all(self) -> None:
        member = GroupMember(agent_id="agent-1", receive_strategy=ReceiveStrategy.MENTION_ONLY)
        msg = _msg("agent-2", "hey @all", mentions=["all"])
        assert should_receive(member, msg) is True

    def test_keyword_receives_on_match(self) -> None:
        member = GroupMember(
            agent_id="agent-1",
            receive_strategy=ReceiveStrategy.KEYWORD,
            keywords=["urgent", "review"],
        )
        msg = _msg("agent-2", "this is urgent")
        assert should_receive(member, msg) is True

    def test_keyword_skips_on_no_match(self) -> None:
        member = GroupMember(
            agent_id="agent-1",
            receive_strategy=ReceiveStrategy.KEYWORD,
            keywords=["urgent", "review"],
        )
        msg = _msg("agent-2", "nothing special here")
        assert should_receive(member, msg) is False

    def test_keyword_is_case_insensitive(self) -> None:
        member = GroupMember(
            agent_id="agent-1",
            receive_strategy=ReceiveStrategy.KEYWORD,
            keywords=["urgent"],
        )
        msg = _msg("agent-2", "This is URGENT please")
        assert should_receive(member, msg) is True

    def test_none_strategy_never_receives(self) -> None:
        member = GroupMember(agent_id="agent-1", receive_strategy=ReceiveStrategy.NONE)
        msg = _msg("agent-2", "hello everyone")
        assert should_receive(member, msg) is False

    def test_at_all_overrides_none_strategy(self) -> None:
        member = GroupMember(agent_id="agent-1", receive_strategy=ReceiveStrategy.NONE)
        msg = _msg("agent-2", "attention @all", mentions=["all"])
        assert should_receive(member, msg) is True

    def test_at_all_overrides_keyword_strategy(self) -> None:
        member = GroupMember(
            agent_id="agent-1",
            receive_strategy=ReceiveStrategy.KEYWORD,
            keywords=["urgent"],
        )
        msg = _msg("agent-2", "nothing keyword but @all", mentions=["all"])
        assert should_receive(member, msg) is True

    def test_agent_does_not_receive_own_messages(self) -> None:
        member = GroupMember(agent_id="agent-1", receive_strategy=ReceiveStrategy.ALL)
        msg = _msg("agent-1", "I said this myself")
        assert should_receive(member, msg) is False


# ---------------------------------------------------------------------------
# build_context
# ---------------------------------------------------------------------------


class TestBuildContext:
    def test_full_visibility_returns_all_messages(self) -> None:
        member = GroupMember(
            agent_id="agent-1",
            receive_strategy=ReceiveStrategy.ALL,
            visibility=VisibilityStrategy.FULL,
        )
        messages = [
            _msg("agent-2", "hello"),
            _msg("agent-3", "world"),
            _msg("agent-1", "my own reply"),
        ]
        result = build_context(member, messages)
        assert result == messages

    def test_received_only_filters_correctly(self) -> None:
        member = GroupMember(
            agent_id="agent-1",
            receive_strategy=ReceiveStrategy.MENTION_ONLY,
            visibility=VisibilityStrategy.RECEIVED_ONLY,
        )
        msg_mentioned = _msg("agent-2", "hey @agent-1", mentions=["agent-1"])
        msg_not_mentioned = _msg("agent-2", "hey @agent-3", mentions=["agent-3"])
        msg_own = GroupMessage(
            id="msg-own",
            group_id="grp-1",
            sender_type="agent",
            sender_id="agent-1",
            content="my own reply",
            timestamp=NOW,
        )
        messages = [msg_mentioned, msg_not_mentioned, msg_own]
        result = build_context(member, messages)
        assert msg_mentioned in result
        assert msg_not_mentioned not in result
        assert msg_own in result
