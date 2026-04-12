"""SQLite-backed store for group chat CRUD operations."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

import aiosqlite

from eeagentforge.groupchat.models import GroupChat, GroupMember, GroupMessage

_CREATE_TABLES = """
CREATE TABLE IF NOT EXISTS group_chats (
    group_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    dispatch_mode TEXT DEFAULT 'parallel',
    max_rounds INTEGER DEFAULT 10,
    max_agent_depth INTEGER DEFAULT 5,
    current_round INTEGER DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT
);
CREATE TABLE IF NOT EXISTS group_members (
    group_id TEXT REFERENCES group_chats(group_id) ON DELETE CASCADE,
    agent_id TEXT NOT NULL,
    receive_strategy TEXT DEFAULT 'all',
    visibility TEXT DEFAULT 'full',
    keywords TEXT DEFAULT '[]',
    priority INTEGER DEFAULT 0,
    depends_on TEXT DEFAULT '[]',
    PRIMARY KEY (group_id, agent_id)
);
CREATE TABLE IF NOT EXISTS group_messages (
    id TEXT PRIMARY KEY,
    group_id TEXT REFERENCES group_chats(group_id) ON DELETE CASCADE,
    sender_type TEXT NOT NULL,
    sender_id TEXT NOT NULL,
    content TEXT NOT NULL,
    mentions TEXT DEFAULT '[]',
    metadata TEXT DEFAULT '{}',
    timestamp TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_group_messages_group_id ON group_messages(group_id);
CREATE INDEX IF NOT EXISTS idx_group_messages_timestamp ON group_messages(group_id, timestamp);
"""


class GroupChatStore:
    """Async SQLite store for group chat, member, and message CRUD."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        self.conn: aiosqlite.Connection | None = None

    async def initialize(self) -> None:
        self.conn = await aiosqlite.connect(self.db_path)
        await self.conn.execute("PRAGMA foreign_keys = ON")
        await self.conn.executescript(_CREATE_TABLES)
        await self.conn.commit()

    async def close(self) -> None:
        if self.conn is not None:
            await self.conn.close()
            self.conn = None

    # ------------------------------------------------------------------
    # Group CRUD
    # ------------------------------------------------------------------

    async def create_group(self, group: GroupChat) -> None:
        assert self.conn is not None
        await self.conn.execute(
            """
            INSERT INTO group_chats
                (group_id, name, dispatch_mode, max_rounds, max_agent_depth,
                 current_round, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                group.group_id,
                group.name,
                group.dispatch_mode,
                group.max_rounds,
                group.max_agent_depth,
                group.current_round,
                group.created_at.isoformat(),
                group.updated_at.isoformat() if group.updated_at else None,
            ),
        )
        for member in group.members:
            await self._insert_member(group.group_id, member)
        await self.conn.commit()

    async def get_group(self, group_id: str) -> GroupChat | None:
        assert self.conn is not None
        async with self.conn.execute(
            "SELECT group_id, name, dispatch_mode, max_rounds, max_agent_depth, "
            "current_round, created_at, updated_at FROM group_chats WHERE group_id = ?",
            (group_id,),
        ) as cursor:
            row = await cursor.fetchone()

        if row is None:
            return None

        members = await self._load_members(group_id)
        return _row_to_group(row, members)

    async def list_groups(self) -> list[GroupChat]:
        assert self.conn is not None
        async with self.conn.execute(
            "SELECT group_id, name, dispatch_mode, max_rounds, max_agent_depth, "
            "current_round, created_at, updated_at FROM group_chats ORDER BY created_at DESC"
        ) as cursor:
            rows = await cursor.fetchall()

        groups: list[GroupChat] = []
        for row in rows:
            members = await self._load_members(row[0])
            groups.append(_row_to_group(row, members))
        return groups

    async def delete_group(self, group_id: str) -> None:
        assert self.conn is not None
        await self.conn.execute("DELETE FROM group_chats WHERE group_id = ?", (group_id,))
        await self.conn.commit()

    async def update_group(self, group_id: str, **kwargs: Any) -> None:
        """Update group-level fields (name, dispatch_mode, max_rounds, max_agent_depth)."""
        assert self.conn is not None
        if not kwargs:
            return
        kwargs["updated_at"] = datetime.now(timezone.utc).isoformat()
        set_clauses = ", ".join(f"{k} = ?" for k in kwargs)
        values = list(kwargs.values()) + [group_id]
        await self.conn.execute(
            f"UPDATE group_chats SET {set_clauses} WHERE group_id = ?",
            values,
        )
        await self.conn.commit()

    async def increment_round(self, group_id: str) -> None:
        assert self.conn is not None
        updated_at = datetime.now(timezone.utc).isoformat()
        await self.conn.execute(
            "UPDATE group_chats SET current_round = current_round + 1, updated_at = ? "
            "WHERE group_id = ?",
            (updated_at, group_id),
        )
        await self.conn.commit()

    # ------------------------------------------------------------------
    # Member CRUD
    # ------------------------------------------------------------------

    async def add_member(self, group_id: str, member: GroupMember) -> None:
        assert self.conn is not None
        await self._insert_member(group_id, member)
        await self.conn.commit()

    async def update_member(self, group_id: str, agent_id: str, **kwargs: Any) -> None:
        assert self.conn is not None
        if not kwargs:
            return
        set_clauses = ", ".join(f"{k} = ?" for k in kwargs)
        values = list(kwargs.values()) + [group_id, agent_id]
        await self.conn.execute(
            f"UPDATE group_members SET {set_clauses} WHERE group_id = ? AND agent_id = ?",
            values,
        )
        await self.conn.commit()

    async def remove_member(self, group_id: str, agent_id: str) -> None:
        assert self.conn is not None
        await self.conn.execute(
            "DELETE FROM group_members WHERE group_id = ? AND agent_id = ?",
            (group_id, agent_id),
        )
        await self.conn.commit()

    # ------------------------------------------------------------------
    # Message CRUD
    # ------------------------------------------------------------------

    async def add_message(self, message: GroupMessage) -> None:
        assert self.conn is not None
        await self.conn.execute(
            """
            INSERT INTO group_messages
                (id, group_id, sender_type, sender_id, content, mentions, metadata, timestamp)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                message.id,
                message.group_id,
                message.sender_type,
                message.sender_id,
                message.content,
                json.dumps(message.mentions),
                json.dumps(message.metadata),
                message.timestamp.isoformat(),
            ),
        )
        await self.conn.commit()

    async def get_messages(self, group_id: str, limit: int = 200) -> list[GroupMessage]:
        assert self.conn is not None
        async with self.conn.execute(
            "SELECT id, group_id, sender_type, sender_id, content, mentions, metadata, timestamp "
            "FROM group_messages WHERE group_id = ? ORDER BY timestamp ASC LIMIT ?",
            (group_id, limit),
        ) as cursor:
            rows = await cursor.fetchall()
        return [_row_to_message(row) for row in rows]

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    async def _insert_member(self, group_id: str, member: GroupMember) -> None:
        assert self.conn is not None
        await self.conn.execute(
            """
            INSERT INTO group_members
                (group_id, agent_id, receive_strategy, visibility, keywords, priority, depends_on)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                group_id,
                member.agent_id,
                member.receive_strategy.value,
                member.visibility.value,
                json.dumps(member.keywords),
                member.priority,
                json.dumps(member.depends_on),
            ),
        )

    async def _load_members(self, group_id: str) -> list[GroupMember]:
        assert self.conn is not None
        async with self.conn.execute(
            "SELECT agent_id, receive_strategy, visibility, keywords, priority, depends_on "
            "FROM group_members WHERE group_id = ? ORDER BY priority ASC",
            (group_id,),
        ) as cursor:
            rows = await cursor.fetchall()
        return [_row_to_member(row) for row in rows]


# ------------------------------------------------------------------
# Row conversion helpers
# ------------------------------------------------------------------


def _row_to_group(row: tuple, members: list[GroupMember]) -> GroupChat:  # type: ignore[type-arg]
    (group_id, name, dispatch_mode, max_rounds, max_agent_depth,
     current_round, created_at, updated_at) = row
    return GroupChat(
        group_id=group_id,
        name=name,
        dispatch_mode=dispatch_mode,
        max_rounds=max_rounds,
        max_agent_depth=max_agent_depth,
        current_round=current_round,
        created_at=datetime.fromisoformat(created_at),
        updated_at=datetime.fromisoformat(updated_at) if updated_at else None,
        members=members,
    )


def _row_to_member(row: tuple) -> GroupMember:  # type: ignore[type-arg]
    agent_id, receive_strategy, visibility, keywords, priority, depends_on = row
    return GroupMember(
        agent_id=agent_id,
        receive_strategy=receive_strategy,
        visibility=visibility,
        keywords=json.loads(keywords),
        priority=priority,
        depends_on=json.loads(depends_on),
    )


def _row_to_message(row: tuple) -> GroupMessage:  # type: ignore[type-arg]
    msg_id, group_id, sender_type, sender_id, content, mentions, metadata, timestamp = row
    return GroupMessage(
        id=msg_id,
        group_id=group_id,
        sender_type=sender_type,
        sender_id=sender_id,
        content=content,
        mentions=json.loads(mentions),
        metadata=json.loads(metadata),
        timestamp=datetime.fromisoformat(timestamp),
    )
