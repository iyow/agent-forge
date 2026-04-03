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
