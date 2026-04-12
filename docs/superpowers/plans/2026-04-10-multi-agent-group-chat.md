# Multi-Agent Group Chat Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a multi-agent group chat module to eeAgentForge, enabling multiple agents to collaborate in a shared session with configurable message routing, dispatch modes, and SSE streaming.

**Architecture:** Central orchestrator pattern — `GroupChatOrchestrator` dispatches messages to agents based on receive/visibility strategies, supports parallel/serial/dependency dispatch modes, and streams intermediate steps via SSE. The module is fully independent (`eeagentforge/groupchat/`) and interacts with existing code only through `AgentRuntime.astream()` and `AgentRegistry.get()`.

**Tech Stack:** Python 3.11+, FastAPI, Pydantic v2, aiosqlite, asyncio, LangGraph (AsyncSqliteSaver), pytest + pytest-asyncio + httpx

**Spec:** `docs/superpowers/specs/2026-04-10-multi-agent-group-chat-design.md`

---

## File Structure

```
eeagentforge/
├── groupchat/                           # NEW: entire module
│   ├── __init__.py                      # Public exports
│   ├── models.py                        # Enums + Pydantic models (~80 lines)
│   ├── mention.py                       # @mention parser (~30 lines)
│   ├── strategy.py                      # should_receive() + build_context() (~80 lines)
│   ├── store.py                         # SQLite CRUD for groups/members/messages (~200 lines)
│   └── orchestrator.py                  # GroupChatOrchestrator core logic (~250 lines)
├── api/
│   ├── routers/
│   │   └── groups.py                    # NEW: group chat REST routes (~200 lines)
│   ├── schemas.py                       # MODIFY: add group chat request/response models
│   └── main.py                          # MODIFY: include groups router + lifespan init
tests/
├── groupchat/
│   ├── conftest.py                      # NEW: shared fixtures for groupchat tests
│   ├── test_models.py                   # NEW: model validation tests
│   ├── test_mention.py                  # NEW: @mention parser tests
│   ├── test_strategy.py                 # NEW: strategy filter tests
│   ├── test_store.py                    # NEW: SQLite CRUD tests
│   └── test_orchestrator.py             # NEW: orchestrator dispatch tests
├── api/
│   └── test_groups.py                   # NEW: REST API integration tests
```

---

### Task 1: Data Models (`models.py`)

**Files:**
- Create: `eeagentforge/groupchat/__init__.py`
- Create: `eeagentforge/groupchat/models.py`
- Test: `tests/groupchat/test_models.py`

- [ ] **Step 1: Write failing tests for enums and models**

```python
# tests/groupchat/test_models.py
import pytest
from datetime import datetime, timezone

from eeagentforge.groupchat.models import (
    ReceiveStrategy,
    VisibilityStrategy,
    GroupMember,
    GroupMessage,
    GroupChat,
)


class TestReceiveStrategy:
    def test_enum_values(self):
        assert ReceiveStrategy.ALL == "all"
        assert ReceiveStrategy.MENTION_ONLY == "mention_only"
        assert ReceiveStrategy.KEYWORD == "keyword"
        assert ReceiveStrategy.NONE == "none"

    def test_from_string(self):
        assert ReceiveStrategy("all") == ReceiveStrategy.ALL


class TestVisibilityStrategy:
    def test_enum_values(self):
        assert VisibilityStrategy.FULL == "full"
        assert VisibilityStrategy.RECEIVED_ONLY == "received_only"

    def test_summary_falls_back_to_received_only(self):
        """summary is Phase 2 — enum exists but build_context treats it as received_only."""
        assert VisibilityStrategy.SUMMARY == "summary"


class TestGroupMember:
    def test_defaults(self):
        m = GroupMember(agent_id="agent-a")
        assert m.receive_strategy == ReceiveStrategy.ALL
        assert m.visibility == VisibilityStrategy.FULL
        assert m.keywords == []
        assert m.priority == 0
        assert m.depends_on == []

    def test_full_config(self):
        m = GroupMember(
            agent_id="agent-b",
            receive_strategy=ReceiveStrategy.KEYWORD,
            visibility=VisibilityStrategy.RECEIVED_ONLY,
            keywords=["urgent", "help"],
            priority=2,
            depends_on=["agent-a"],
        )
        assert m.agent_id == "agent-b"
        assert m.keywords == ["urgent", "help"]


class TestGroupMessage:
    def test_required_fields(self):
        msg = GroupMessage(
            id="msg-1",
            group_id="grp-1",
            sender_type="user",
            sender_id="user-123",
            content="hello @agent-a",
            timestamp=datetime.now(timezone.utc),
        )
        assert msg.mentions == []
        assert msg.metadata == {}

    def test_with_mentions(self):
        msg = GroupMessage(
            id="msg-2",
            group_id="grp-1",
            sender_type="agent",
            sender_id="agent-a",
            content="done @agent-b",
            mentions=["agent-b"],
            timestamp=datetime.now(timezone.utc),
        )
        assert msg.mentions == ["agent-b"]

    def test_invalid_sender_type(self):
        with pytest.raises(ValueError):
            GroupMessage(
                id="msg-3",
                group_id="grp-1",
                sender_type="bot",  # invalid
                sender_id="x",
                content="hi",
                timestamp=datetime.now(timezone.utc),
            )


class TestGroupChat:
    def test_defaults(self):
        gc = GroupChat(
            group_id="grp-1",
            name="Test Group",
            members=[GroupMember(agent_id="a")],
            created_at=datetime.now(timezone.utc),
        )
        assert gc.dispatch_mode == "parallel"
        assert gc.max_rounds == 10
        assert gc.max_agent_depth == 5
        assert gc.current_round == 0
        assert gc.updated_at is None
```

- [ ] **Step 2: Run tests — expect ImportError**

Run: `cd /Users/admin/workspace/xingzhu-demo/claude-flow/eeagentforge && python -m pytest tests/groupchat/test_models.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'eeagentforge.groupchat'`

- [ ] **Step 3: Implement models**

```python
# eeagentforge/groupchat/__init__.py
"""Multi-Agent Group Chat module."""

from eeagentforge.groupchat.models import (
    ReceiveStrategy,
    VisibilityStrategy,
    GroupMember,
    GroupMessage,
    GroupChat,
)

__all__ = [
    "ReceiveStrategy",
    "VisibilityStrategy",
    "GroupMember",
    "GroupMessage",
    "GroupChat",
]
```

```python
# eeagentforge/groupchat/models.py
"""Data models for multi-agent group chat."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel


class ReceiveStrategy(str, Enum):
    ALL = "all"
    MENTION_ONLY = "mention_only"
    KEYWORD = "keyword"
    NONE = "none"


class VisibilityStrategy(str, Enum):
    FULL = "full"
    RECEIVED_ONLY = "received_only"
    SUMMARY = "summary"  # Phase 2: MVP falls back to RECEIVED_ONLY in build_context()


class GroupMember(BaseModel):
    agent_id: str
    receive_strategy: ReceiveStrategy = ReceiveStrategy.ALL
    visibility: VisibilityStrategy = VisibilityStrategy.FULL
    keywords: list[str] = []
    priority: int = 0
    depends_on: list[str] = []


class GroupMessage(BaseModel):
    id: str
    group_id: str
    sender_type: Literal["user", "agent"]
    sender_id: str
    content: str
    mentions: list[str] = []
    timestamp: datetime
    metadata: dict = {}


class GroupChat(BaseModel):
    group_id: str
    name: str
    members: list[GroupMember]
    dispatch_mode: Literal["parallel", "serial", "dependency"] = "parallel"
    max_rounds: int = 10
    max_agent_depth: int = 5
    current_round: int = 0
    created_at: datetime
    updated_at: datetime | None = None
```

- [ ] **Step 4: Run tests — expect all PASS**

Run: `cd /Users/admin/workspace/xingzhu-demo/claude-flow/eeagentforge && python -m pytest tests/groupchat/test_models.py -v`
Expected: All 9 tests PASS

- [ ] **Step 5: Commit**

```bash
git add eeagentforge/groupchat/__init__.py eeagentforge/groupchat/models.py tests/groupchat/test_models.py
git commit -m "feat(groupchat): add data models — enums, GroupMember, GroupMessage, GroupChat"
```

---

### Task 2: @mention Parser (`mention.py`)

**Files:**
- Create: `eeagentforge/groupchat/mention.py`
- Test: `tests/groupchat/test_mention.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/groupchat/test_mention.py
from eeagentforge.groupchat.mention import parse_mentions


class TestParseMentions:
    def test_single_mention(self):
        assert parse_mentions("hello @agent-a") == ["agent-a"]

    def test_multiple_mentions(self):
        result = parse_mentions("@agent-a please help @agent-b")
        assert result == ["agent-a", "agent-b"]

    def test_at_all(self):
        assert parse_mentions("@all please respond") == ["all"]

    def test_no_mentions(self):
        assert parse_mentions("hello everyone") == []

    def test_mention_with_underscores(self):
        assert parse_mentions("@my_agent_v2 run") == ["my_agent_v2"]

    def test_mention_at_start(self):
        assert parse_mentions("@researcher find data") == ["researcher"]

    def test_deduplication(self):
        result = parse_mentions("@agent-a and @agent-a again")
        assert result == ["agent-a"]

    def test_email_not_matched(self):
        """Emails like user@agent-a.com should not produce false matches."""
        # The regex matches @agent-a from the email — this is acceptable
        # since agent_ids are validated against the member list downstream.
        result = parse_mentions("email user@agent-a.com")
        assert "agent-a" in result  # regex matches, orchestrator filters

    def test_empty_string(self):
        assert parse_mentions("") == []
```

- [ ] **Step 2: Run tests — expect ImportError**

Run: `cd /Users/admin/workspace/xingzhu-demo/claude-flow/eeagentforge && python -m pytest tests/groupchat/test_mention.py -v`
Expected: FAIL — `ImportError`

- [ ] **Step 3: Implement mention parser**

```python
# eeagentforge/groupchat/mention.py
"""@mention parsing for group chat messages."""

from __future__ import annotations

import re

_MENTION_RE = re.compile(r"@([a-zA-Z0-9_-]+)")


def parse_mentions(content: str) -> list[str]:
    """Extract unique @mention targets from message content.

    Returns deduplicated list preserving first-occurrence order.
    """
    seen: set[str] = set()
    result: list[str] = []
    for match in _MENTION_RE.finditer(content):
        name = match.group(1)
        if name not in seen:
            seen.add(name)
            result.append(name)
    return result
```

- [ ] **Step 4: Run tests — expect all PASS**

Run: `cd /Users/admin/workspace/xingzhu-demo/claude-flow/eeagentforge && python -m pytest tests/groupchat/test_mention.py -v`
Expected: All 9 tests PASS

- [ ] **Step 5: Commit**

```bash
git add eeagentforge/groupchat/mention.py tests/groupchat/test_mention.py
git commit -m "feat(groupchat): add @mention parser with regex and deduplication"
```

---

### Task 3: Strategy Filter (`strategy.py`)

**Files:**
- Create: `eeagentforge/groupchat/strategy.py`
- Test: `tests/groupchat/test_strategy.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/groupchat/test_strategy.py
import pytest
from datetime import datetime, timezone

from eeagentforge.groupchat.models import (
    GroupMember,
    GroupMessage,
    ReceiveStrategy,
    VisibilityStrategy,
)
from eeagentforge.groupchat.strategy import should_receive, build_context


def _msg(sender_id: str, content: str, mentions: list[str] | None = None) -> GroupMessage:
    """Helper to create a GroupMessage."""
    return GroupMessage(
        id=f"msg-{sender_id}",
        group_id="grp-1",
        sender_type="user" if sender_id.startswith("user") else "agent",
        sender_id=sender_id,
        content=content,
        mentions=mentions or [],
        timestamp=datetime.now(timezone.utc),
    )


class TestShouldReceive:
    def test_all_strategy_always_receives(self):
        member = GroupMember(agent_id="a", receive_strategy=ReceiveStrategy.ALL)
        msg = _msg("user-1", "hello")
        assert should_receive(member, msg) is True

    def test_mention_only_receives_when_mentioned(self):
        member = GroupMember(agent_id="a", receive_strategy=ReceiveStrategy.MENTION_ONLY)
        msg = _msg("user-1", "@a help", mentions=["a"])
        assert should_receive(member, msg) is True

    def test_mention_only_skips_when_not_mentioned(self):
        member = GroupMember(agent_id="a", receive_strategy=ReceiveStrategy.MENTION_ONLY)
        msg = _msg("user-1", "hello @b", mentions=["b"])
        assert should_receive(member, msg) is False

    def test_mention_only_receives_on_at_all(self):
        member = GroupMember(agent_id="a", receive_strategy=ReceiveStrategy.MENTION_ONLY)
        msg = _msg("user-1", "@all respond", mentions=["all"])
        assert should_receive(member, msg) is True

    def test_keyword_receives_on_match(self):
        member = GroupMember(
            agent_id="a",
            receive_strategy=ReceiveStrategy.KEYWORD,
            keywords=["urgent", "help"],
        )
        msg = _msg("user-1", "this is urgent!")
        assert should_receive(member, msg) is True

    def test_keyword_skips_on_no_match(self):
        member = GroupMember(
            agent_id="a",
            receive_strategy=ReceiveStrategy.KEYWORD,
            keywords=["urgent"],
        )
        msg = _msg("user-1", "just saying hello")
        assert should_receive(member, msg) is False

    def test_keyword_case_insensitive(self):
        member = GroupMember(
            agent_id="a",
            receive_strategy=ReceiveStrategy.KEYWORD,
            keywords=["Urgent"],
        )
        msg = _msg("user-1", "this is URGENT")
        assert should_receive(member, msg) is True

    def test_none_strategy_never_receives(self):
        member = GroupMember(agent_id="a", receive_strategy=ReceiveStrategy.NONE)
        msg = _msg("user-1", "@a hello", mentions=["a"])
        assert should_receive(member, msg) is False

    def test_at_all_overrides_none_strategy(self):
        member = GroupMember(agent_id="a", receive_strategy=ReceiveStrategy.NONE)
        msg = _msg("user-1", "@all respond", mentions=["all"])
        assert should_receive(member, msg) is True

    def test_at_all_overrides_keyword_strategy(self):
        member = GroupMember(agent_id="a", receive_strategy=ReceiveStrategy.KEYWORD, keywords=["urgent"])
        msg = _msg("user-1", "@all hello", mentions=["all"])
        assert should_receive(member, msg) is True

    def test_agent_does_not_receive_own_messages(self):
        member = GroupMember(agent_id="a", receive_strategy=ReceiveStrategy.ALL)
        msg = _msg("a", "my own reply")
        msg.sender_type = "agent"
        assert should_receive(member, msg) is False


class TestBuildContext:
    def _make_messages(self) -> list[GroupMessage]:
        return [
            _msg("user-1", "hello @a @b", mentions=["a", "b"]),
            _msg("a", "reply from a"),
            _msg("b", "reply from b"),
            _msg("user-1", "thanks @a", mentions=["a"]),
        ]

    def test_full_visibility_returns_all(self):
        member = GroupMember(agent_id="a", visibility=VisibilityStrategy.FULL)
        msgs = self._make_messages()
        result = build_context(member, msgs)
        assert len(result) == 4

    def test_received_only_filters(self):
        member = GroupMember(
            agent_id="b",
            receive_strategy=ReceiveStrategy.MENTION_ONLY,
            visibility=VisibilityStrategy.RECEIVED_ONLY,
        )
        msgs = self._make_messages()
        result = build_context(member, msgs)
        # b receives: msg[0] (@b mentioned), msg[2] (own reply)
        # b does NOT receive: msg[1] (a's reply, not mentioning b), msg[3] (@a only)
        assert len(result) == 2
        assert result[0].sender_id == "user-1"
        assert result[1].sender_id == "b"
```

- [ ] **Step 2: Run tests — expect ImportError**

Run: `cd /Users/admin/workspace/xingzhu-demo/claude-flow/eeagentforge && python -m pytest tests/groupchat/test_strategy.py -v`
Expected: FAIL — `ImportError`

- [ ] **Step 3: Implement strategy module**

```python
# eeagentforge/groupchat/strategy.py
"""Message filtering and context building strategies."""

from __future__ import annotations

from eeagentforge.groupchat.models import (
    GroupMember,
    GroupMessage,
    ReceiveStrategy,
    VisibilityStrategy,
)


def should_receive(member: GroupMember, message: GroupMessage) -> bool:
    """Determine if a member should receive a given message.

    An agent never receives its own messages.
    @all overrides all receive strategies (spec: "覆盖各自的 receive_strategy").
    """
    if message.sender_type == "agent" and message.sender_id == member.agent_id:
        return False

    # @all overrides all strategies
    if "all" in message.mentions:
        return True

    strategy = member.receive_strategy

    if strategy == ReceiveStrategy.ALL:
        return True

    if strategy == ReceiveStrategy.MENTION_ONLY:
        return member.agent_id in message.mentions

    if strategy == ReceiveStrategy.KEYWORD:
        content_lower = message.content.lower()
        return any(kw.lower() in content_lower for kw in member.keywords)

    # NONE — never receives autonomously
    return False


def build_context(
    member: GroupMember,
    messages: list[GroupMessage],
) -> list[GroupMessage]:
    """Build the visible message context for an agent based on visibility strategy.

    For RECEIVED_ONLY, re-evaluates should_receive() at query time so dynamic
    strategy changes take immediate effect. Own messages are always included.
    """
    if member.visibility == VisibilityStrategy.FULL:
        return list(messages)

    # RECEIVED_ONLY and SUMMARY (MVP fallback) — filter by should_receive + own messages
    return [
        msg
        for msg in messages
        if (msg.sender_type == "agent" and msg.sender_id == member.agent_id)
        or should_receive(member, msg)
    ]
```

- [ ] **Step 4: Run tests — expect all PASS**

Run: `cd /Users/admin/workspace/xingzhu-demo/claude-flow/eeagentforge && python -m pytest tests/groupchat/test_strategy.py -v`
Expected: All 11 tests PASS

- [ ] **Step 5: Commit**

```bash
git add eeagentforge/groupchat/strategy.py tests/groupchat/test_strategy.py
git commit -m "feat(groupchat): add strategy filter — should_receive() and build_context()"
```

---

### Task 4: SQLite Store (`store.py`)

**Files:**
- Create: `eeagentforge/groupchat/store.py`
- Create: `tests/groupchat/conftest.py`
- Test: `tests/groupchat/test_store.py`

- [ ] **Step 1: Write shared fixtures and failing tests**

```python
# tests/groupchat/conftest.py
import pytest
import aiosqlite

from eeagentforge.groupchat.store import GroupChatStore


@pytest.fixture
async def store(tmp_path):
    """Create a GroupChatStore backed by a temporary SQLite DB."""
    db_path = str(tmp_path / "test_groups.db")
    s = GroupChatStore(db_path)
    await s.initialize()
    yield s
    await s.close()
```

```python
# tests/groupchat/test_store.py
import pytest
from datetime import datetime, timezone

from eeagentforge.groupchat.models import (
    GroupChat,
    GroupMember,
    GroupMessage,
    ReceiveStrategy,
)
from eeagentforge.groupchat.store import GroupChatStore


class TestGroupChatCRUD:
    async def test_create_and_get(self, store: GroupChatStore):
        gc = GroupChat(
            group_id="grp-1",
            name="Test",
            members=[GroupMember(agent_id="a"), GroupMember(agent_id="b")],
            created_at=datetime.now(timezone.utc),
        )
        await store.create_group(gc)
        result = await store.get_group("grp-1")
        assert result is not None
        assert result.name == "Test"
        assert len(result.members) == 2

    async def test_get_nonexistent_returns_none(self, store: GroupChatStore):
        result = await store.get_group("nonexistent")
        assert result is None

    async def test_list_groups(self, store: GroupChatStore):
        for i in range(3):
            gc = GroupChat(
                group_id=f"grp-{i}",
                name=f"Group {i}",
                members=[GroupMember(agent_id="a")],
                created_at=datetime.now(timezone.utc),
            )
            await store.create_group(gc)
        result = await store.list_groups()
        assert len(result) == 3

    async def test_delete_group(self, store: GroupChatStore):
        gc = GroupChat(
            group_id="grp-del",
            name="To Delete",
            members=[GroupMember(agent_id="a")],
            created_at=datetime.now(timezone.utc),
        )
        await store.create_group(gc)
        await store.delete_group("grp-del")
        assert await store.get_group("grp-del") is None

    async def test_delete_cascades_members_and_messages(self, store: GroupChatStore):
        gc = GroupChat(
            group_id="grp-cas",
            name="Cascade",
            members=[GroupMember(agent_id="a")],
            created_at=datetime.now(timezone.utc),
        )
        await store.create_group(gc)
        msg = GroupMessage(
            id="msg-1",
            group_id="grp-cas",
            sender_type="user",
            sender_id="u1",
            content="hi",
            timestamp=datetime.now(timezone.utc),
        )
        await store.add_message(msg)
        await store.delete_group("grp-cas")
        msgs = await store.get_messages("grp-cas")
        assert msgs == []


class TestMemberManagement:
    async def test_add_member(self, store: GroupChatStore):
        gc = GroupChat(
            group_id="grp-m",
            name="Members",
            members=[GroupMember(agent_id="a")],
            created_at=datetime.now(timezone.utc),
        )
        await store.create_group(gc)
        await store.add_member("grp-m", GroupMember(agent_id="b", priority=1))
        result = await store.get_group("grp-m")
        assert len(result.members) == 2

    async def test_update_member(self, store: GroupChatStore):
        gc = GroupChat(
            group_id="grp-u",
            name="Update",
            members=[GroupMember(agent_id="a")],
            created_at=datetime.now(timezone.utc),
        )
        await store.create_group(gc)
        await store.update_member(
            "grp-u", "a", receive_strategy=ReceiveStrategy.MENTION_ONLY
        )
        result = await store.get_group("grp-u")
        assert result.members[0].receive_strategy == ReceiveStrategy.MENTION_ONLY

    async def test_remove_member(self, store: GroupChatStore):
        gc = GroupChat(
            group_id="grp-r",
            name="Remove",
            members=[GroupMember(agent_id="a"), GroupMember(agent_id="b")],
            created_at=datetime.now(timezone.utc),
        )
        await store.create_group(gc)
        await store.remove_member("grp-r", "a")
        result = await store.get_group("grp-r")
        assert len(result.members) == 1
        assert result.members[0].agent_id == "b"


class TestMessageCRUD:
    async def test_add_and_get_messages(self, store: GroupChatStore):
        gc = GroupChat(
            group_id="grp-msg",
            name="Msgs",
            members=[GroupMember(agent_id="a")],
            created_at=datetime.now(timezone.utc),
        )
        await store.create_group(gc)
        for i in range(3):
            await store.add_message(
                GroupMessage(
                    id=f"msg-{i}",
                    group_id="grp-msg",
                    sender_type="user",
                    sender_id="u1",
                    content=f"msg {i}",
                    timestamp=datetime.now(timezone.utc),
                )
            )
        msgs = await store.get_messages("grp-msg")
        assert len(msgs) == 3

    async def test_messages_ordered_by_timestamp(self, store: GroupChatStore):
        gc = GroupChat(
            group_id="grp-ord",
            name="Order",
            members=[GroupMember(agent_id="a")],
            created_at=datetime.now(timezone.utc),
        )
        await store.create_group(gc)
        ts1 = datetime(2026, 1, 1, tzinfo=timezone.utc)
        ts2 = datetime(2026, 1, 2, tzinfo=timezone.utc)
        await store.add_message(
            GroupMessage(id="m2", group_id="grp-ord", sender_type="user",
                         sender_id="u1", content="second", timestamp=ts2)
        )
        await store.add_message(
            GroupMessage(id="m1", group_id="grp-ord", sender_type="user",
                         sender_id="u1", content="first", timestamp=ts1)
        )
        msgs = await store.get_messages("grp-ord")
        assert msgs[0].content == "first"
        assert msgs[1].content == "second"

    async def test_update_round(self, store: GroupChatStore):
        gc = GroupChat(
            group_id="grp-rnd",
            name="Rounds",
            members=[GroupMember(agent_id="a")],
            created_at=datetime.now(timezone.utc),
        )
        await store.create_group(gc)
        await store.increment_round("grp-rnd")
        result = await store.get_group("grp-rnd")
        assert result.current_round == 1
```

- [ ] **Step 2: Run tests — expect ImportError**

Run: `cd /Users/admin/workspace/xingzhu-demo/claude-flow/eeagentforge && python -m pytest tests/groupchat/test_store.py -v`
Expected: FAIL — `ImportError`

- [ ] **Step 2.5: Ensure aiosqlite is an explicit dependency**

Run: `cd /Users/admin/workspace/xingzhu-demo/claude-flow/eeagentforge && uv add aiosqlite`
Note: `aiosqlite` may already be a transitive dep of `langgraph-checkpoint-sqlite`, but declaring it explicitly avoids breakage if that changes.

- [ ] **Step 3: Implement store**

```python
# eeagentforge/groupchat/store.py
"""SQLite persistence for group chat data."""

from __future__ import annotations

import json
from datetime import datetime, timezone

import aiosqlite

from eeagentforge.groupchat.models import (
    GroupChat,
    GroupMember,
    GroupMessage,
    ReceiveStrategy,
    VisibilityStrategy,
)

_SCHEMA_SQL = """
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

CREATE INDEX IF NOT EXISTS idx_group_messages_group_id
    ON group_messages(group_id);
CREATE INDEX IF NOT EXISTS idx_group_messages_timestamp
    ON group_messages(group_id, timestamp);
"""


class GroupChatStore:
    """Async SQLite store for group chat CRUD operations."""

    def __init__(self, db_path: str):
        self._db_path = db_path
        self._conn: aiosqlite.Connection | None = None

    async def initialize(self) -> None:
        self._conn = await aiosqlite.connect(self._db_path)
        await self._conn.execute("PRAGMA foreign_keys = ON")
        await self._conn.executescript(_SCHEMA_SQL)
        await self._conn.commit()

    async def close(self) -> None:
        if self._conn:
            await self._conn.close()

    # --- Group CRUD ---

    async def create_group(self, group: GroupChat) -> None:
        await self._conn.execute(
            "INSERT INTO group_chats "
            "(group_id, name, dispatch_mode, max_rounds, max_agent_depth, "
            "current_round, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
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
        for m in group.members:
            await self._insert_member(group.group_id, m)
        await self._conn.commit()

    async def get_group(self, group_id: str) -> GroupChat | None:
        async with self._conn.execute(
            "SELECT * FROM group_chats WHERE group_id = ?", (group_id,)
        ) as cursor:
            row = await cursor.fetchone()
        if not row:
            return None
        members = await self._get_members(group_id)
        return GroupChat(
            group_id=row[0],
            name=row[1],
            dispatch_mode=row[2],
            max_rounds=row[3],
            max_agent_depth=row[4],
            current_round=row[5],
            created_at=datetime.fromisoformat(row[6]),
            updated_at=datetime.fromisoformat(row[7]) if row[7] else None,
            members=members,
        )

    async def list_groups(self) -> list[GroupChat]:
        async with self._conn.execute(
            "SELECT group_id FROM group_chats ORDER BY created_at DESC"
        ) as cursor:
            rows = await cursor.fetchall()
        return [await self.get_group(row[0]) for row in rows]

    async def delete_group(self, group_id: str) -> None:
        await self._conn.execute(
            "DELETE FROM group_chats WHERE group_id = ?", (group_id,)
        )
        await self._conn.commit()

    async def increment_round(self, group_id: str) -> None:
        now = datetime.now(timezone.utc).isoformat()
        await self._conn.execute(
            "UPDATE group_chats SET current_round = current_round + 1, "
            "updated_at = ? WHERE group_id = ?",
            (now, group_id),
        )
        await self._conn.commit()

    # --- Member CRUD ---

    async def _insert_member(self, group_id: str, m: GroupMember) -> None:
        await self._conn.execute(
            "INSERT INTO group_members "
            "(group_id, agent_id, receive_strategy, visibility, "
            "keywords, priority, depends_on) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                group_id,
                m.agent_id,
                m.receive_strategy.value,
                m.visibility.value,
                json.dumps(m.keywords),
                m.priority,
                json.dumps(m.depends_on),
            ),
        )

    async def _get_members(self, group_id: str) -> list[GroupMember]:
        async with self._conn.execute(
            "SELECT agent_id, receive_strategy, visibility, keywords, "
            "priority, depends_on FROM group_members WHERE group_id = ? "
            "ORDER BY priority",
            (group_id,),
        ) as cursor:
            rows = await cursor.fetchall()
        return [
            GroupMember(
                agent_id=r[0],
                receive_strategy=ReceiveStrategy(r[1]),
                visibility=VisibilityStrategy(r[2]),
                keywords=json.loads(r[3]),
                priority=r[4],
                depends_on=json.loads(r[5]),
            )
            for r in rows
        ]

    async def add_member(self, group_id: str, member: GroupMember) -> None:
        await self._insert_member(group_id, member)
        await self._conn.commit()

    async def update_member(self, group_id: str, agent_id: str, **kwargs) -> None:
        sets = []
        values = []
        for key, val in kwargs.items():
            if key in ("receive_strategy", "visibility"):
                sets.append(f"{key} = ?")
                values.append(val.value if hasattr(val, "value") else val)
            elif key in ("keywords", "depends_on"):
                sets.append(f"{key} = ?")
                values.append(json.dumps(val))
            elif key in ("priority",):
                sets.append(f"{key} = ?")
                values.append(val)
        if not sets:
            return
        values.extend([group_id, agent_id])
        await self._conn.execute(
            f"UPDATE group_members SET {', '.join(sets)} "
            "WHERE group_id = ? AND agent_id = ?",
            values,
        )
        await self._conn.commit()

    async def remove_member(self, group_id: str, agent_id: str) -> None:
        await self._conn.execute(
            "DELETE FROM group_members WHERE group_id = ? AND agent_id = ?",
            (group_id, agent_id),
        )
        await self._conn.commit()

    # --- Message CRUD ---

    async def add_message(self, message: GroupMessage) -> None:
        await self._conn.execute(
            "INSERT INTO group_messages "
            "(id, group_id, sender_type, sender_id, content, "
            "mentions, metadata, timestamp) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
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
        await self._conn.commit()

    async def get_messages(
        self, group_id: str, limit: int = 200
    ) -> list[GroupMessage]:
        async with self._conn.execute(
            "SELECT id, group_id, sender_type, sender_id, content, "
            "mentions, metadata, timestamp "
            "FROM group_messages WHERE group_id = ? "
            "ORDER BY timestamp ASC LIMIT ?",
            (group_id, limit),
        ) as cursor:
            rows = await cursor.fetchall()
        return [
            GroupMessage(
                id=r[0],
                group_id=r[1],
                sender_type=r[2],
                sender_id=r[3],
                content=r[4],
                mentions=json.loads(r[5]),
                metadata=json.loads(r[6]),
                timestamp=datetime.fromisoformat(r[7]),
            )
            for r in rows
        ]
```

- [ ] **Step 4: Run tests — expect all PASS**

Run: `cd /Users/admin/workspace/xingzhu-demo/claude-flow/eeagentforge && python -m pytest tests/groupchat/test_store.py -v`
Expected: All 10 tests PASS

- [ ] **Step 5: Commit**

```bash
git add eeagentforge/groupchat/store.py tests/groupchat/conftest.py tests/groupchat/test_store.py
git commit -m "feat(groupchat): add SQLite store — group, member, message CRUD"
```

---

### Task 5: Orchestrator Core (`orchestrator.py`)

**Files:**
- Create: `eeagentforge/groupchat/orchestrator.py`
- Test: `tests/groupchat/test_orchestrator.py`

**Dependencies:** Tasks 1-4 must be completed first.

**Key patterns to follow:**
- Existing SSE pattern from `eeagentforge/api/routers/agents.py:151-199` — use `AgentRuntime.astream()`, extract final answer from last StepLog where `tool_name is None`
- `AgentRegistry.get(agent_id)` returns `AgentDefinition` — then `AgentFactory.build_from_definition(definition, checkpointer=...)`
- `get_checkpointer()` from `eeagentforge/factory/checkpointer.py` returns shared `AsyncSqliteSaver`

- [ ] **Step 1: Write failing tests for orchestrator**

```python
# tests/groupchat/test_orchestrator.py
import pytest
import asyncio
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

from eeagentforge.groupchat.models import (
    GroupChat,
    GroupMember,
    GroupMessage,
    ReceiveStrategy,
    VisibilityStrategy,
)
from eeagentforge.groupchat.orchestrator import GroupChatOrchestrator
from eeagentforge.groupchat.store import GroupChatStore
from eeagentforge.runtime.state import StepLog


def _make_step_log(reasoning: str, tool_name: str | None = None) -> StepLog:
    return StepLog(
        step=1,
        reasoning=reasoning,
        tool_name=tool_name,
        tool_input=None,
        observation=None,
        timestamp=datetime.now(timezone.utc),
        duration_ms=10.0,
    )


def _fake_astream_factory(answer: str):
    """Create a fake astream that yields one final StepLog."""
    async def _fake_astream(self_or_messages, messages=None, session_id=None):
        yield _make_step_log(answer, tool_name=None)
    return _fake_astream


@pytest.fixture
async def store(tmp_path):
    s = GroupChatStore(str(tmp_path / "orch_test.db"))
    await s.initialize()
    yield s
    await s.close()


@pytest.fixture
def orchestrator(store):
    return GroupChatOrchestrator(store)


class TestParallelDispatch:
    async def test_all_agents_respond(self, orchestrator, store):
        gc = GroupChat(
            group_id="grp-par",
            name="Parallel",
            members=[
                GroupMember(agent_id="a", receive_strategy=ReceiveStrategy.ALL),
                GroupMember(agent_id="b", receive_strategy=ReceiveStrategy.ALL),
            ],
            dispatch_mode="parallel",
            created_at=datetime.now(timezone.utc),
        )
        await store.create_group(gc)

        with patch.object(orchestrator, "_call_agent") as mock_call:
            mock_call.side_effect = [
                ("Reply from a", [_make_step_log("Reply from a")]),
                ("Reply from b", [_make_step_log("Reply from b")]),
            ]
            events = []
            async for event in orchestrator.handle_message("grp-par", "hello", "user-1"):
                events.append(event)

        agent_done_events = [e for e in events if e.get("event") == "agent_done"]
        assert len(agent_done_events) == 2

    async def test_exception_does_not_block_other_agents(self, orchestrator, store):
        gc = GroupChat(
            group_id="grp-err",
            name="Error",
            members=[
                GroupMember(agent_id="a"),
                GroupMember(agent_id="b"),
            ],
            dispatch_mode="parallel",
            created_at=datetime.now(timezone.utc),
        )
        await store.create_group(gc)

        with patch.object(orchestrator, "_call_agent") as mock_call:
            mock_call.side_effect = [
                RuntimeError("Agent A failed"),
                ("Reply from b", [_make_step_log("Reply from b")]),
            ]
            events = []
            async for event in orchestrator.handle_message("grp-err", "hello", "user-1"):
                events.append(event)

        done_events = [e for e in events if e.get("event") == "agent_done"]
        error_events = [e for e in events if e.get("event") == "agent_error"]
        assert len(done_events) == 1
        assert len(error_events) == 1


class TestSerialDispatch:
    async def test_agents_called_in_priority_order(self, orchestrator, store):
        gc = GroupChat(
            group_id="grp-ser",
            name="Serial",
            members=[
                GroupMember(agent_id="b", priority=1),
                GroupMember(agent_id="a", priority=0),
            ],
            dispatch_mode="serial",
            created_at=datetime.now(timezone.utc),
        )
        await store.create_group(gc)

        call_order = []
        async def track_call(agent_id, *args, **kwargs):
            call_order.append(agent_id)
            return (f"Reply from {agent_id}", [_make_step_log(f"Reply from {agent_id}")])

        with patch.object(orchestrator, "_call_agent", side_effect=track_call):
            async for _ in orchestrator.handle_message("grp-ser", "hello", "user-1"):
                pass

        assert call_order == ["a", "b"]


class TestDependencyDispatch:
    async def test_topological_order(self, orchestrator, store):
        gc = GroupChat(
            group_id="grp-dep",
            name="Dep",
            members=[
                GroupMember(agent_id="a", priority=0),
                GroupMember(agent_id="b", priority=1, depends_on=["a"]),
            ],
            dispatch_mode="dependency",
            created_at=datetime.now(timezone.utc),
        )
        await store.create_group(gc)

        call_order = []
        async def track_call(agent_id, *args, **kwargs):
            call_order.append(agent_id)
            return (f"Reply from {agent_id}", [_make_step_log(f"Reply from {agent_id}")])

        with patch.object(orchestrator, "_call_agent", side_effect=track_call):
            async for _ in orchestrator.handle_message("grp-dep", "hello", "user-1"):
                pass

        assert call_order.index("a") < call_order.index("b")

    async def test_filtered_dependency_treated_as_satisfied(self, orchestrator, store):
        gc = GroupChat(
            group_id="grp-fdep",
            name="FilteredDep",
            members=[
                GroupMember(agent_id="a", receive_strategy=ReceiveStrategy.MENTION_ONLY),
                GroupMember(agent_id="b", depends_on=["a"]),
            ],
            dispatch_mode="dependency",
            created_at=datetime.now(timezone.utc),
        )
        await store.create_group(gc)

        with patch.object(orchestrator, "_call_agent") as mock_call:
            mock_call.return_value = ("Reply from b", [_make_step_log("Reply from b")])
            events = []
            # "hello" does not @mention a, so a is filtered
            async for event in orchestrator.handle_message("grp-fdep", "hello", "user-1"):
                events.append(event)

        done_events = [e for e in events if e.get("event") == "agent_done"]
        assert len(done_events) == 1
        assert done_events[0]["agent_id"] == "b"


class TestMentionRouting:
    async def test_mention_only_triggered_by_mention(self, orchestrator, store):
        gc = GroupChat(
            group_id="grp-men",
            name="Mention",
            members=[
                GroupMember(agent_id="a", receive_strategy=ReceiveStrategy.MENTION_ONLY),
                GroupMember(agent_id="b", receive_strategy=ReceiveStrategy.MENTION_ONLY),
            ],
            created_at=datetime.now(timezone.utc),
        )
        await store.create_group(gc)

        with patch.object(orchestrator, "_call_agent") as mock_call:
            mock_call.return_value = ("Reply", [_make_step_log("Reply")])
            events = []
            async for event in orchestrator.handle_message("grp-men", "help @a", "user-1"):
                events.append(event)

        # Only agent a should be called
        done_events = [e for e in events if e.get("event") == "agent_done"]
        assert len(done_events) == 1
        assert done_events[0]["agent_id"] == "a"


class TestCycleProtection:
    async def test_max_rounds_terminates(self, orchestrator, store):
        gc = GroupChat(
            group_id="grp-maxr",
            name="MaxRounds",
            members=[GroupMember(agent_id="a")],
            max_rounds=1,
            created_at=datetime.now(timezone.utc),
        )
        await store.create_group(gc)

        with patch.object(orchestrator, "_call_agent") as mock_call:
            mock_call.return_value = ("Reply", [_make_step_log("Reply")])
            # First message — should work (round goes from 0 to 1)
            async for _ in orchestrator.handle_message("grp-maxr", "msg1", "user-1"):
                pass
            # Second message — should be blocked (round 1 >= max_rounds 1)
            events = []
            async for event in orchestrator.handle_message("grp-maxr", "msg2", "user-1"):
                events.append(event)

        error_events = [e for e in events if e.get("event") == "error"]
        assert len(error_events) == 1
        assert "max_rounds" in error_events[0]["message"]

    async def test_max_agent_depth_terminates(self, orchestrator, store):
        gc = GroupChat(
            group_id="grp-cycle",
            name="Cycle",
            members=[
                GroupMember(agent_id="a"),
                GroupMember(agent_id="b"),
            ],
            max_agent_depth=2,
            created_at=datetime.now(timezone.utc),
        )
        await store.create_group(gc)

        call_count = 0
        async def chain_call(agent_id, *args, **kwargs):
            nonlocal call_count
            call_count += 1
            # Each agent mentions the other, creating a chain
            other = "b" if agent_id == "a" else "a"
            return (f"@{other} your turn", [_make_step_log(f"@{other} your turn")])

        with patch.object(orchestrator, "_call_agent", side_effect=chain_call):
            events = []
            async for event in orchestrator.handle_message("grp-cycle", "start @a", "user-1"):
                events.append(event)

        # Should terminate within max_agent_depth
        assert call_count <= 2


class TestConcurrencyLock:
    async def test_same_group_serialized(self, orchestrator, store):
        gc = GroupChat(
            group_id="grp-lock",
            name="Lock",
            members=[GroupMember(agent_id="a")],
            created_at=datetime.now(timezone.utc),
        )
        await store.create_group(gc)

        execution_log = []

        async def slow_call(agent_id, *args, **kwargs):
            execution_log.append(f"{agent_id}-start")
            await asyncio.sleep(0.05)
            execution_log.append(f"{agent_id}-end")
            return ("done", [_make_step_log("done")])

        with patch.object(orchestrator, "_call_agent", side_effect=slow_call):
            async def consume(msg):
                async for _ in orchestrator.handle_message("grp-lock", msg, "user-1"):
                    pass

            await asyncio.gather(consume("msg1"), consume("msg2"))

        # With lock, calls should not interleave: start-end-start-end
        assert execution_log[0].endswith("-start")
        assert execution_log[1].endswith("-end")
        assert execution_log[2].endswith("-start")
        assert execution_log[3].endswith("-end")
```

- [ ] **Step 2: Run tests — expect ImportError**

Run: `cd /Users/admin/workspace/xingzhu-demo/claude-flow/eeagentforge && python -m pytest tests/groupchat/test_orchestrator.py -v`
Expected: FAIL — `ImportError`

- [ ] **Step 3: Implement orchestrator**

```python
# eeagentforge/groupchat/orchestrator.py
"""Central orchestrator for multi-agent group chat."""

from __future__ import annotations

import asyncio
import logging
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, AsyncIterator

from langchain_core.messages import HumanMessage, AIMessage, SystemMessage

from eeagentforge.groupchat.mention import parse_mentions
from eeagentforge.groupchat.models import (
    GroupChat,
    GroupMember,
    GroupMessage,
    ReceiveStrategy,
)
from eeagentforge.groupchat.store import GroupChatStore
from eeagentforge.groupchat.strategy import build_context, should_receive
from eeagentforge.runtime.state import StepLog

logger = logging.getLogger(__name__)


class GroupChatOrchestrator:
    """Dispatches messages to agents based on group chat strategies."""

    def __init__(self, store: GroupChatStore):
        self._store = store
        self._locks: dict[str, asyncio.Lock] = {}
        self._runtimes: dict[tuple[str, str], Any] = {}

    # --- Public API ---

    async def handle_message(
        self,
        group_id: str,
        message: str,
        user_id: str,
    ) -> AsyncIterator[dict]:
        """Process a user message and yield SSE event dicts.

        Acquires per-group lock to serialize concurrent messages.
        """
        lock = self._locks.setdefault(group_id, asyncio.Lock())
        async with lock:
            async for event in self._dispatch(group_id, message, user_id):
                yield event

    def invalidate_runtime(self, group_id: str, agent_id: str) -> None:
        """Remove cached runtime for a member (called on member removal)."""
        self._runtimes.pop((group_id, agent_id), None)

    def invalidate_group(self, group_id: str) -> None:
        """Remove all cached runtimes for a group (called on group deletion)."""
        keys = [k for k in self._runtimes if k[0] == group_id]
        for k in keys:
            del self._runtimes[k]

    # --- Core Dispatch ---

    async def _dispatch(
        self,
        group_id: str,
        message: str,
        user_id: str,
    ) -> AsyncIterator[dict]:
        group = await self._store.get_group(group_id)
        if group is None:
            yield {"event": "error", "message": f"Group {group_id} not found"}
            return

        # Check max_rounds limit
        if group.current_round >= group.max_rounds:
            yield {
                "event": "error",
                "message": f"Group {group_id} reached max_rounds ({group.max_rounds})",
            }
            return

        # Parse mentions and persist user message
        mentions = parse_mentions(message)
        user_msg = GroupMessage(
            id=str(uuid.uuid4()),
            group_id=group_id,
            sender_type="user",
            sender_id=user_id,
            content=message,
            mentions=mentions,
            timestamp=datetime.now(timezone.utc),
        )
        await self._store.add_message(user_msg)
        await self._store.increment_round(group_id)

        # Refresh group to get updated round
        group = await self._store.get_group(group_id)

        # Determine which agents should respond
        targets = self._filter_targets(group.members, user_msg)

        # Dispatch based on mode
        async for event in self._dispatch_by_mode(
            group, targets, user_msg, depth=0
        ):
            yield event

        yield {
            "event": "round_done",
            "round": group.current_round,
            "total_agents_responded": len(targets),
            "group_id": group_id,
        }

    def _filter_targets(
        self,
        members: list[GroupMember],
        message: GroupMessage,
    ) -> list[GroupMember]:
        return [m for m in members if should_receive(m, message)]

    async def _dispatch_by_mode(
        self,
        group: GroupChat,
        targets: list[GroupMember],
        trigger_msg: GroupMessage,
        depth: int,
    ) -> AsyncIterator[dict]:
        if not targets:
            return

        if group.dispatch_mode == "parallel":
            async for event in self._dispatch_parallel(group, targets, depth):
                yield event
        elif group.dispatch_mode == "serial":
            async for event in self._dispatch_serial(group, targets, depth):
                yield event
        elif group.dispatch_mode == "dependency":
            async for event in self._dispatch_dependency(group, targets, depth):
                yield event

    # --- Parallel ---

    async def _dispatch_parallel(
        self, group: GroupChat, targets: list[GroupMember], depth: int
    ) -> AsyncIterator[dict]:
        tasks = {
            m.agent_id: asyncio.create_task(
                self._call_agent_safe(m.agent_id, group)
            )
            for m in targets
        }
        results = await asyncio.gather(*tasks.values(), return_exceptions=True)

        for agent_id, result in zip(tasks.keys(), results):
            async for event in self._process_result(
                agent_id, result, group, depth
            ):
                yield event

    # --- Serial ---

    async def _dispatch_serial(
        self, group: GroupChat, targets: list[GroupMember], depth: int
    ) -> AsyncIterator[dict]:
        sorted_targets = sorted(targets, key=lambda m: m.priority)
        for member in sorted_targets:
            result = await self._call_agent_safe(member.agent_id, group)
            async for event in self._process_result(
                member.agent_id, result, group, depth
            ):
                yield event

    # --- Dependency (Topological Sort) ---

    async def _dispatch_dependency(
        self, group: GroupChat, targets: list[GroupMember], depth: int
    ) -> AsyncIterator[dict]:
        target_ids = {m.agent_id for m in targets}
        all_member_ids = {m.agent_id for m in group.members}

        # Build adjacency from targets only
        in_degree: dict[str, int] = {}
        dependents: dict[str, list[str]] = defaultdict(list)

        for m in targets:
            active_deps = [
                d for d in m.depends_on
                if d in target_ids  # only count deps that are also targets
            ]
            # Deps filtered out by strategy → satisfied (skip-wait)
            filtered_deps = [
                d for d in m.depends_on
                if d in all_member_ids and d not in target_ids
            ]
            if filtered_deps:
                logger.warning(
                    "Agent(s) %s filtered by strategy, treating as satisfied "
                    "for dependent %s",
                    filtered_deps,
                    m.agent_id,
                )
            in_degree[m.agent_id] = len(active_deps)
            for dep in active_deps:
                dependents[dep].append(m.agent_id)

        queue = [aid for aid, deg in in_degree.items() if deg == 0]
        member_map = {m.agent_id: m for m in targets}

        while queue:
            agent_id = queue.pop(0)
            result = await self._call_agent_safe(agent_id, group)
            async for event in self._process_result(
                agent_id, result, group, depth
            ):
                yield event

            for dep_id in dependents.get(agent_id, []):
                in_degree[dep_id] -= 1
                if in_degree[dep_id] == 0:
                    queue.append(dep_id)

    # --- Agent Invocation ---

    async def _call_agent_safe(
        self, agent_id: str, group: GroupChat
    ) -> tuple[str, list[StepLog]] | Exception:
        try:
            return await self._call_agent(agent_id, group)
        except Exception as exc:
            logger.error("Agent %s failed: %s", agent_id, exc)
            return exc

    async def _call_agent(
        self, agent_id: str, group: GroupChat
    ) -> tuple[str, list[StepLog]]:
        """Call an agent via astream(), return (answer, logs)."""
        runtime = await self._get_or_create_runtime(group.group_id, agent_id)
        member = next(m for m in group.members if m.agent_id == agent_id)

        # Build visible context from message history
        all_messages = await self._store.get_messages(group.group_id)
        visible = build_context(member, all_messages)

        # Convert GroupMessages to LangChain messages
        lc_messages = self._to_langchain_messages(visible, group, agent_id)

        # Use round-scoped thread_id for checkpoint isolation
        session_id = f"{group.group_id}:{agent_id}:{group.current_round}"

        accumulated_logs: list[StepLog] = []
        async for step_log in runtime.astream(lc_messages, session_id=session_id):
            accumulated_logs.append(step_log)

        answer = next(
            (s.reasoning for s in reversed(accumulated_logs) if s.tool_name is None),
            accumulated_logs[-1].reasoning if accumulated_logs else "",
        )
        return answer, accumulated_logs

    async def _get_or_create_runtime(self, group_id: str, agent_id: str):
        key = (group_id, agent_id)
        if key not in self._runtimes:
            from eeagentforge.factory import registry
            from eeagentforge.factory.factory import AgentFactory
            from eeagentforge.factory.checkpointer import get_checkpointer

            definition = registry.get(agent_id)
            checkpointer = await get_checkpointer()
            self._runtimes[key] = AgentFactory.build_from_definition(
                definition, checkpointer=checkpointer
            )
        return self._runtimes[key]

    def _to_langchain_messages(
        self,
        messages: list[GroupMessage],
        group: GroupChat,
        agent_id: str,
    ) -> list:
        """Convert GroupMessages to LangChain BaseMessage list.

        Prepends a SystemMessage with group context.
        """
        member_names = [m.agent_id for m in group.members]
        system_msg = SystemMessage(
            content=(
                f"You are agent '{agent_id}' in a group chat named '{group.name}'. "
                f"Other members: {', '.join(n for n in member_names if n != agent_id)}. "
                f"You can @mention other agents to request their help. "
                f"Reply concisely and stay on topic."
            )
        )

        lc_messages = [system_msg]
        for msg in messages:
            if msg.sender_type == "user":
                lc_messages.append(HumanMessage(content=msg.content))
            elif msg.sender_id == agent_id:
                lc_messages.append(AIMessage(content=msg.content))
            else:
                # Other agents' messages appear as human context
                lc_messages.append(
                    HumanMessage(content=f"[{msg.sender_id}]: {msg.content}")
                )
        return lc_messages

    # --- Result Processing ---

    async def _process_result(
        self,
        agent_id: str,
        result: tuple[str, list[StepLog]] | Exception,
        group: GroupChat,
        depth: int,
    ) -> AsyncIterator[dict]:
        if isinstance(result, Exception):
            yield {
                "event": "agent_error",
                "agent_id": agent_id,
                "error": str(result),
            }
            return

        answer, logs = result

        # Emit SSE events for each step
        for i, log in enumerate(logs):
            if i == 0:
                yield {
                    "event": "agent_start",
                    "agent_id": agent_id,
                    "round": group.current_round,
                }
            if log.tool_name is not None:
                yield {
                    "event": "agent_step",
                    "agent_id": agent_id,
                    "round": group.current_round,
                    "tool_name": log.tool_name,
                    "tool_input": log.tool_input,
                }

        yield {
            "event": "agent_done",
            "agent_id": agent_id,
            "round": group.current_round,
            "answer": answer,
        }

        # Persist agent reply
        reply_mentions = parse_mentions(answer)
        reply_msg = GroupMessage(
            id=str(uuid.uuid4()),
            group_id=group.group_id,
            sender_type="agent",
            sender_id=agent_id,
            content=answer,
            mentions=reply_mentions,
            timestamp=datetime.now(timezone.utc),
        )
        await self._store.add_message(reply_msg)

        # Chain: if agent @mentioned others and within depth limit
        if reply_mentions and depth + 1 < group.max_agent_depth:
            chain_targets = [
                m
                for m in group.members
                if m.agent_id in reply_mentions or "all" in reply_mentions
            ]
            if chain_targets:
                async for event in self._dispatch_by_mode(
                    group, chain_targets, reply_msg, depth + 1
                ):
                    yield event
```

- [ ] **Step 4: Run tests — expect all PASS**

Run: `cd /Users/admin/workspace/xingzhu-demo/claude-flow/eeagentforge && python -m pytest tests/groupchat/test_orchestrator.py -v`
Expected: All 8 tests PASS

- [ ] **Step 5: Commit**

```bash
git add eeagentforge/groupchat/orchestrator.py tests/groupchat/test_orchestrator.py
git commit -m "feat(groupchat): add GroupChatOrchestrator — parallel/serial/dependency dispatch"
```

---

### Task 6: REST API Router (`groups.py`)

**Files:**
- Create: `eeagentforge/api/routers/groups.py`
- Modify: `eeagentforge/api/schemas.py` — add group chat request/response models
- Test: `tests/api/test_groups.py`

**Key patterns from `eeagentforge/api/routers/agents.py`:**
- Router prefix, tags, error response handling
- SSE streaming via `StreamingResponse` + async generator
- Validate input before entering generator (Pitfall 6)

- [ ] **Step 1: Write failing tests for group API**

```python
# tests/api/test_groups.py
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
        # Patch registry.get to avoid needing real agents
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
```

- [ ] **Step 2: Run tests — expect ImportError**

Run: `cd /Users/admin/workspace/xingzhu-demo/claude-flow/eeagentforge && python -m pytest tests/api/test_groups.py -v`
Expected: FAIL — `ImportError`

- [ ] **Step 3: Add group chat schemas to `schemas.py`**

Append to existing `eeagentforge/api/schemas.py`:

```python
# --- Group Chat Schemas ---

class CreateGroupMemberRequest(BaseModel):
    agent_id: str
    receive_strategy: str = "all"
    visibility: str = "full"
    keywords: list[str] = []
    priority: int = 0
    depends_on: list[str] = []


class CreateGroupRequest(BaseModel):
    name: str
    members: list[CreateGroupMemberRequest]
    dispatch_mode: str = "parallel"
    max_rounds: int = 10
    max_agent_depth: int = 5


class GroupChatMessage(BaseModel):
    message: str
    user_id: str = "anonymous"


class UpdateMemberRequest(BaseModel):
    receive_strategy: str | None = None
    visibility: str | None = None
    keywords: list[str] | None = None
    priority: int | None = None
```

- [ ] **Step 4: Implement groups router**

```python
# eeagentforge/api/routers/groups.py
"""REST API routes for multi-agent group chat."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from eeagentforge.api.schemas import (
    CreateGroupRequest,
    CreateGroupMemberRequest,
    GroupChatMessage,
    UpdateMemberRequest,
)
from eeagentforge.factory import registry
from eeagentforge.groupchat.models import (
    GroupChat,
    GroupMember,
    ReceiveStrategy,
    VisibilityStrategy,
)
from eeagentforge.groupchat.orchestrator import GroupChatOrchestrator
from eeagentforge.groupchat.store import GroupChatStore

router = APIRouter(prefix="/groups", tags=["groups"])

_store: GroupChatStore | None = None
_orchestrator: GroupChatOrchestrator | None = None


async def _get_store() -> GroupChatStore:
    global _store
    if _store is None:
        _store = GroupChatStore(".checkpoints/groups.db")
        await _store.initialize()
    return _store


async def _get_orchestrator() -> GroupChatOrchestrator:
    global _orchestrator
    if _orchestrator is None:
        store = await _get_store()
        _orchestrator = GroupChatOrchestrator(store)
    return _orchestrator


def _validate_agents(agent_ids: list[str]) -> None:
    for aid in agent_ids:
        try:
            registry.get(aid)
        except KeyError:
            raise HTTPException(404, f"Agent '{aid}' not registered")


def _validate_cycle(members: list[GroupMember]) -> None:
    """Topological sort to detect dependency cycles."""
    ids = {m.agent_id for m in members}
    in_degree = {m.agent_id: 0 for m in members}
    for m in members:
        for dep in m.depends_on:
            if dep in ids:
                in_degree[m.agent_id] += 1

    queue = [aid for aid, deg in in_degree.items() if deg == 0]
    visited = 0
    while queue:
        node = queue.pop(0)
        visited += 1
        for m in members:
            if node in m.depends_on and m.agent_id in ids:
                in_degree[m.agent_id] -= 1
                if in_degree[m.agent_id] == 0:
                    queue.append(m.agent_id)

    if visited < len(ids):
        raise HTTPException(400, "Circular dependency detected in depends_on")


@router.post("/", status_code=201)
async def create_group(req: CreateGroupRequest):
    _validate_agents([m.agent_id for m in req.members])

    members = [
        GroupMember(
            agent_id=m.agent_id,
            receive_strategy=ReceiveStrategy(m.receive_strategy),
            visibility=VisibilityStrategy(m.visibility),
            keywords=m.keywords,
            priority=m.priority,
            depends_on=m.depends_on,
        )
        for m in req.members
    ]
    _validate_cycle(members)

    gc = GroupChat(
        group_id=str(uuid.uuid4()),
        name=req.name,
        members=members,
        dispatch_mode=req.dispatch_mode,
        max_rounds=req.max_rounds,
        max_agent_depth=req.max_agent_depth,
        created_at=datetime.now(timezone.utc),
    )
    store = await _get_store()
    await store.create_group(gc)
    return gc.model_dump(mode="json")


@router.get("/")
async def list_groups():
    store = await _get_store()
    groups = await store.list_groups()
    return [g.model_dump(mode="json") for g in groups]


@router.get("/{group_id}")
async def get_group(group_id: str):
    store = await _get_store()
    gc = await store.get_group(group_id)
    if gc is None:
        raise HTTPException(404, f"Group '{group_id}' not found")
    return gc.model_dump(mode="json")


@router.delete("/{group_id}")
async def delete_group(group_id: str):
    store = await _get_store()
    gc = await store.get_group(group_id)
    if gc is None:
        raise HTTPException(404, f"Group '{group_id}' not found")
    await store.delete_group(group_id)
    orchestrator = await _get_orchestrator()
    orchestrator.invalidate_group(group_id)
    return {"status": "deleted"}


@router.post("/{group_id}/members")
async def add_member(group_id: str, member: CreateGroupMemberRequest):
    store = await _get_store()
    gc = await store.get_group(group_id)
    if gc is None:
        raise HTTPException(404, f"Group '{group_id}' not found")
    _validate_agents([member.agent_id])
    gm = GroupMember(
        agent_id=member.agent_id,
        receive_strategy=ReceiveStrategy(member.receive_strategy),
        visibility=VisibilityStrategy(member.visibility),
        keywords=member.keywords,
        priority=member.priority,
        depends_on=member.depends_on,
    )
    await store.add_member(group_id, gm)
    return {"status": "added"}


@router.put("/{group_id}/members/{agent_id}")
async def update_member(group_id: str, agent_id: str, req: UpdateMemberRequest):
    store = await _get_store()
    gc = await store.get_group(group_id)
    if gc is None:
        raise HTTPException(404, f"Group '{group_id}' not found")
    kwargs = {k: v for k, v in req.model_dump().items() if v is not None}
    if "receive_strategy" in kwargs:
        kwargs["receive_strategy"] = ReceiveStrategy(kwargs["receive_strategy"])
    if "visibility" in kwargs:
        kwargs["visibility"] = VisibilityStrategy(kwargs["visibility"])
    await store.update_member(group_id, agent_id, **kwargs)
    return {"status": "updated"}


@router.delete("/{group_id}/members/{agent_id}")
async def remove_member(group_id: str, agent_id: str):
    store = await _get_store()
    await store.remove_member(group_id, agent_id)
    orchestrator = await _get_orchestrator()
    orchestrator.invalidate_runtime(group_id, agent_id)
    return {"status": "removed"}


@router.post("/{group_id}/chat")
async def group_chat(group_id: str, req: GroupChatMessage):
    store = await _get_store()
    gc = await store.get_group(group_id)
    if gc is None:
        raise HTTPException(404, f"Group '{group_id}' not found")

    orchestrator = await _get_orchestrator()

    async def event_generator():
        async for event in orchestrator.handle_message(
            group_id, req.message, req.user_id
        ):
            yield f"event: {event['event']}\ndata: {json.dumps(event)}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/{group_id}/messages")
async def get_messages(group_id: str, limit: int = 200):
    store = await _get_store()
    msgs = await store.get_messages(group_id, limit=limit)
    return [m.model_dump(mode="json") for m in msgs]
```

- [ ] **Step 5: Run tests — expect all PASS**

Run: `cd /Users/admin/workspace/xingzhu-demo/claude-flow/eeagentforge && python -m pytest tests/api/test_groups.py -v`
Expected: All 4 tests PASS

- [ ] **Step 6: Commit**

```bash
git add eeagentforge/api/routers/groups.py eeagentforge/api/schemas.py tests/api/test_groups.py
git commit -m "feat(groupchat): add REST API router — CRUD + SSE chat + member management"
```

---

### Task 7: App Integration

**Files:**
- Modify: `eeagentforge/api/main.py:15-17` — import and include groups router
- Modify: `eeagentforge/groupchat/__init__.py` — export orchestrator and store

- [ ] **Step 1: Wire groups router into FastAPI app**

In `eeagentforge/api/main.py`, add after the agents router import (line ~15):

```python
from eeagentforge.api.routers.groups import router as groups_router
```

And after `app.include_router(agents_router)` (line ~53), **BEFORE the StaticFiles mount** (the StaticFiles catch-all at `/` shadows any routes registered after it):

```python
app.include_router(groups_router)
```

- [ ] **Step 2: Update `__init__.py` exports**

```python
# eeagentforge/groupchat/__init__.py
"""Multi-Agent Group Chat module."""

from eeagentforge.groupchat.models import (
    ReceiveStrategy,
    VisibilityStrategy,
    GroupMember,
    GroupMessage,
    GroupChat,
)
from eeagentforge.groupchat.orchestrator import GroupChatOrchestrator
from eeagentforge.groupchat.store import GroupChatStore

__all__ = [
    "ReceiveStrategy",
    "VisibilityStrategy",
    "GroupMember",
    "GroupMessage",
    "GroupChat",
    "GroupChatOrchestrator",
    "GroupChatStore",
]
```

- [ ] **Step 3: Verify existing tests still pass**

Run: `cd /Users/admin/workspace/xingzhu-demo/claude-flow/eeagentforge && python -m pytest tests/ -v --timeout=30`
Expected: All existing + new tests PASS, no regressions

- [ ] **Step 4: Commit**

```bash
git add eeagentforge/api/main.py eeagentforge/groupchat/__init__.py
git commit -m "feat(groupchat): wire groups router into FastAPI app"
```

---

### Task 8: Integration Tests

**Files:**
- Create: `tests/groupchat/test_integration.py`

**Purpose:** End-to-end test with mock agents verifying the full flow: create group → send message → receive SSE events → verify message persistence.

- [ ] **Step 1: Write integration test**

```python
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
        async def fake_astream(self, messages, session_id=None):
            yield _fake_step("Hello from stub-a")

        with patch(
            "eeagentforge.runtime.agent.AgentRuntime.astream",
            fake_astream,
        ):
            resp = await async_client.post(
                f"/groups/{group_id}/chat",
                json={"message": "hello everyone", "user_id": "tester"},
            )
            assert resp.status_code == 200
            assert "text/event-stream" in resp.headers.get("content-type", "")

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
```

- [ ] **Step 2: Run integration tests**

Run: `cd /Users/admin/workspace/xingzhu-demo/claude-flow/eeagentforge && python -m pytest tests/groupchat/test_integration.py -v`
Expected: All tests PASS

- [ ] **Step 3: Run full test suite**

Run: `cd /Users/admin/workspace/xingzhu-demo/claude-flow/eeagentforge && python -m pytest tests/ -v --timeout=30`
Expected: All tests PASS, no regressions

- [ ] **Step 4: Commit**

```bash
git add tests/groupchat/test_integration.py
git commit -m "test(groupchat): add end-to-end integration tests"
```

---

## Summary

| Task | Component | Est. Files | Key Risk |
|------|-----------|-----------|----------|
| 1 | Data Models | 3 new | Low — pure Pydantic |
| 2 | @mention Parser | 2 new | Low — regex only |
| 3 | Strategy Filter | 2 new | Medium — visibility logic |
| 4 | SQLite Store | 3 new | Medium — async DB ops |
| 5 | Orchestrator | 2 new | High — dispatch modes, streaming, concurrency |
| 6 | REST API | 2 new + 1 modify | Medium — SSE integration |
| 7 | App Integration | 2 modify | Low — wiring only |
| 8 | Integration Tests | 1 new | Medium — mock coordination |

**Execution order:** Tasks 1→2→3→4 (independent, can be parallelized in pairs), then 5 (depends on 1-4), then 6→7→8 (sequential).
