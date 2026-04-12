"""Pydantic request/response schemas for Phase 6 API (per 06-CONTEXT.md D-07, D-10, D-15)."""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, ConfigDict


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str
    session_id: Optional[str] = None


class RegisterAgentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    yaml_content: str


class AgentSummary(BaseModel):
    """Minimal agent info for GET /agents list (API-02)."""
    agent_id: str
    name: str
    model: str
    tool_count: int
    memory_strategy: str


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: Optional[object] = None


class ErrorResponse(BaseModel):
    error: ErrorDetail


class SessionSummary(BaseModel):
    """Session metadata for GET /agents/{id}/sessions (UI-05)."""
    session_id: str
    created_at: str
    last_message_preview: str


class SessionMessage(BaseModel):
    """A single message in a session detail response (UI-05, D-17)."""
    role: str  # "user" | "assistant"
    content: str


class MemoryItem(BaseModel):
    """A single memory entry from mem0 for GET /agents/{id}/memories (UI-06)."""
    memory_id: Optional[str] = None
    memory: Optional[str] = None
    # mem0 returns various key shapes — use flexible model
    model_config = ConfigDict(extra="allow")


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
    depends_on: list[str] | None = None


class UpdateAgentRequest(BaseModel):
    """Partial update for an agent's configuration (PUT /agents/{id})."""
    model_config = ConfigDict(extra="forbid")

    name: str | None = None
    model: str | None = None
    system_prompt: str | None = None
    tools: list[str] | None = None
    max_steps: int | None = None
    memory_strategy: str | None = None
    vector_store: str | None = None
    base_url: str | None = None
    api_key_env: str | None = None
    headers: dict[str, str] | None = None
    extraction_model: str | None = None
    embedder: str | None = None


class UpdateGroupRequest(BaseModel):
    """Partial update for group-level configuration (PUT /groups/{id})."""
    model_config = ConfigDict(extra="forbid")

    name: str | None = None
    dispatch_mode: str | None = None
    max_rounds: int | None = None
    max_agent_depth: int | None = None
