"""Group chat strategy filter: should_receive() and build_context()."""
from __future__ import annotations

from eeagentforge.groupchat.models import (
    GroupMember,
    GroupMessage,
    ReceiveStrategy,
    VisibilityStrategy,
)


def should_receive(member: GroupMember, message: GroupMessage) -> bool:
    """Determine whether a group member should receive a given message.

    Rules (in order of precedence):
    1. Agent never receives its own messages.
    2. @all in mentions overrides all strategies → True.
    3. ALL → True.
    4. MENTION_ONLY → True only if agent_id in mentions.
    5. KEYWORD → True if any keyword (case-insensitive) found in content.
    6. NONE → False.
    """
    # Rule 1: agent never receives its own messages
    if message.sender_type == "agent" and message.sender_id == member.agent_id:
        return False

    # Rule 2: @all overrides everything
    if "all" in message.mentions:
        return True

    strategy = member.receive_strategy

    if strategy is ReceiveStrategy.ALL:
        return True

    if strategy is ReceiveStrategy.MENTION_ONLY:
        return member.agent_id in message.mentions

    if strategy is ReceiveStrategy.KEYWORD:
        content_lower = message.content.lower()
        return any(kw.lower() in content_lower for kw in member.keywords)

    # ReceiveStrategy.NONE
    return False


def build_context(member: GroupMember, messages: list[GroupMessage]) -> list[GroupMessage]:
    """Return the subset of messages visible to this member.

    FULL        → all messages.
    RECEIVED_ONLY → messages where should_receive() is True OR sender is self.
    SUMMARY     → same as RECEIVED_ONLY (Phase 2 MVP fallback).
    """
    if member.visibility is VisibilityStrategy.FULL:
        return messages

    # RECEIVED_ONLY and SUMMARY (MVP fallback)
    def _visible(msg: GroupMessage) -> bool:
        is_own = msg.sender_type == "agent" and msg.sender_id == member.agent_id
        return is_own or should_receive(member, msg)

    return [msg for msg in messages if _visible(msg)]
