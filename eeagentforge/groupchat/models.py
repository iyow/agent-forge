"""Group chat data models."""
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
