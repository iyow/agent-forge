"""Agent router — Phase 6 REST API (D-01 from 06-CONTEXT.md).

Routes:
  GET    /agents/             — list all agents (API-02)
  GET    /agents/{agent_id}   — get single agent detail
  POST   /agents/             — register new agent (API-03)
  DELETE /agents/{agent_id}   — unregister agent
  POST   /agents/{agent_id}/chat — SSE streaming chat (API-01, API-04)
"""
from __future__ import annotations

import json
from typing import Optional

from fastapi import APIRouter
from fastapi.responses import JSONResponse, StreamingResponse

from eeagentforge.api.schemas import (
    AgentSummary,
    ChatRequest,
    RegisterAgentRequest,
    UpdateAgentRequest,
)
from eeagentforge.factory import registry

router = APIRouter(prefix="/agents", tags=["agents"])


def _error_response(status_code: int, code: str, message: str) -> JSONResponse:
    """Return a D-15 error response as a plain JSONResponse (not HTTPException).

    FastAPI wraps HTTPException.detail in {"detail": ...}. To return raw D-15 format
    {"error": {...}} we use JSONResponse directly.
    """
    return JSONResponse(
        status_code=status_code,
        content={
            "error": {
                "code": code,
                "message": message,
                "details": None,
            }
        },
    )


# ---------------------------------------------------------------------------
# GET /agents/tools — list all registered tool names
# ---------------------------------------------------------------------------

@router.get("/tools")
async def list_tools():
    from eeagentforge.tools import registry as tool_registry
    return sorted(tool_registry._tools.keys())


# ---------------------------------------------------------------------------
# GET /agents/ — list all registered agents (API-02)
# ---------------------------------------------------------------------------

@router.get("/", response_model=list[AgentSummary])
async def list_agents():
    """Return all registered agents as AgentSummary list."""
    definitions = registry.list_all()
    return [
        AgentSummary(
            agent_id=d.agent_id,
            name=d.name,
            model=d.model,
            tool_count=len(d.tools),
            memory_strategy=d.memory.strategy,
        )
        for d in definitions
    ]


# ---------------------------------------------------------------------------
# GET /agents/{agent_id} — get single agent detail
# ---------------------------------------------------------------------------

@router.get("/{agent_id}")
async def get_agent(agent_id: str):
    """Return full AgentDefinition for a single agent."""
    try:
        definition = registry.get(agent_id)
    except KeyError:
        return _error_response(404, "agent_not_found", f"Agent '{agent_id}' not registered")
    # Return Pydantic model dict — AgentDefinition is a Pydantic model (from Phase 1)
    return definition.model_dump()


# ---------------------------------------------------------------------------
# POST /agents/ — dynamically register a new agent (API-03)
# ---------------------------------------------------------------------------

@router.post("/", status_code=201)
async def register_agent(req: RegisterAgentRequest):
    """Register a new agent from YAML content string.

    Request body: {"yaml_content": "agent_id: my-agent\\nmodel: ...\\n..."}
    Returns: 201 + AgentDefinition JSON on success.
    Returns 409 if agent_id already registered (D-12).
    Returns 422 if YAML is invalid (D-15).
    """
    from eeagentforge.config.models import AgentDefinition

    # Step 1: Parse YAML string to extract agent_id for duplicate check
    # Use from_yaml_string which calls yaml.safe_load internally (Pitfall 7 + security rule)
    try:
        definition = AgentDefinition.from_yaml_string(req.yaml_content)
    except ValueError as exc:
        return _error_response(422, "invalid_yaml", str(exc))

    # Step 2: Check for duplicate (D-12) — before registering
    existing_ids = [d.agent_id for d in registry.list_all()]
    if definition.agent_id in existing_ids:
        return _error_response(
            409, "agent_already_exists",
            f"Agent '{definition.agent_id}' already registered"
        )

    # Step 3: Store in registry directly (definition already validated)
    registry._agents[definition.agent_id] = definition
    # Return AgentSummary-shaped JSON — same shape as GET /agents/ list response (API-03/UI-02 fix)
    return JSONResponse(
        status_code=201,
        content=AgentSummary(
            agent_id=definition.agent_id,
            name=definition.name,
            model=definition.model,
            tool_count=len(definition.tools),
            memory_strategy=definition.memory.strategy,
        ).model_dump(),
    )


# ---------------------------------------------------------------------------
# DELETE /agents/{agent_id} — unregister agent
# ---------------------------------------------------------------------------

@router.delete("/{agent_id}", status_code=204)
async def delete_agent(agent_id: str):
    """Remove an agent from the registry. Returns 204 on success."""
    try:
        registry.get(agent_id)   # raises KeyError if not found
    except KeyError:
        return _error_response(404, "agent_not_found", f"Agent '{agent_id}' not registered")
    registry.unregister(agent_id)
    return None


# ---------------------------------------------------------------------------
# PUT /agents/{agent_id} — update agent configuration
# ---------------------------------------------------------------------------

@router.put("/{agent_id}")
async def update_agent(agent_id: str, req: UpdateAgentRequest):
    """Update an existing agent's configuration. Returns updated AgentDefinition.

    Only provided (non-None) fields are applied. Memory sub-fields
    (memory_strategy, vector_store, extraction_model, embedder) are merged
    into the existing MemoryConfig.
    """
    try:
        current = registry.get(agent_id)
    except KeyError:
        return _error_response(404, "agent_not_found", f"Agent '{agent_id}' not registered")

    from eeagentforge.config.models import AgentDefinition, MemoryConfig

    # Build updated dict from current definition
    data = current.model_dump()

    # Apply top-level scalar updates
    for field in ("name", "model", "system_prompt", "tools", "max_steps", "base_url", "api_key_env", "headers"):
        value = getattr(req, field)
        if value is not None:
            data[field] = value

    # Merge memory sub-fields into existing memory config
    memory_data = data.get("memory", {})
    if req.memory_strategy is not None:
        memory_data["strategy"] = req.memory_strategy
    if req.vector_store is not None:
        memory_data["vector_store"] = req.vector_store
    if req.extraction_model is not None:
        memory_data["extraction_model"] = req.extraction_model
    if req.embedder is not None:
        memory_data["embedder"] = req.embedder
    data["memory"] = memory_data

    # Validate and store
    try:
        updated = AgentDefinition.model_validate(data)
    except Exception as exc:
        return _error_response(422, "validation_error", str(exc))

    registry._agents[agent_id] = updated
    return updated.model_dump()


# ---------------------------------------------------------------------------
# POST /agents/{agent_id}/chat — SSE streaming chat (API-01, API-04)
# ---------------------------------------------------------------------------

def _not_found(agent_id: str) -> JSONResponse:
    """Return 404 agent_not_found response."""
    return _error_response(404, "agent_not_found", f"Agent '{agent_id}' not registered")


@router.post("/{agent_id}/chat")
async def chat(agent_id: str, req: ChatRequest):
    """SSE streaming chat endpoint (API-01, API-04 from REQUIREMENTS.md).

    Returns text/event-stream. Emits:
      event: step  — one per ReAct reasoning step (StepLog payload)
      event: done  — final event with answer, session_id, total_steps

    Session continuity (D-07/D-08): pass session_id in request body to resume
    a previous conversation. Omit or pass null to start a new session.
    """
    # Validate agent exists BEFORE entering generator (Pitfall 6 in 06-RESEARCH.md)
    try:
        definition = registry.get(agent_id)
    except KeyError:
        return _not_found(agent_id)

    async def event_generator():
        from langchain_core.messages import HumanMessage
        from eeagentforge.factory import get_checkpointer, AgentFactory

        try:
            checkpointer = await get_checkpointer()
            runtime = AgentFactory.build_from_definition(
                definition,
                checkpointer=checkpointer,
            )

            accumulated_logs = []
            session_id = req.session_id  # may be None — astream() auto-generates UUID4

            async for step_log in runtime.astream(
                [HumanMessage(content=req.message)],
                session_id=session_id,
            ):
                accumulated_logs.append(step_log)
                # Build step payload — datetime.isoformat() for JSON safety (Pitfall 3)
                payload = {
                    "step": step_log.step,
                    "reasoning": step_log.reasoning,
                    "tool_name": step_log.tool_name,
                    "tool_input": step_log.tool_input,
                    "observation": step_log.observation,
                    "duration_ms": step_log.duration_ms,
                    "timestamp": step_log.timestamp.isoformat(),
                }
                yield f"event: step\ndata: {json.dumps(payload)}\n\n"

            # After generator exhausts: emit done event (D-04)
            # Derive final answer from last StepLog where tool_name is None (Pitfall 2)
            answer = next(
                (s.reasoning for s in reversed(accumulated_logs) if s.tool_name is None),
                accumulated_logs[-1].reasoning if accumulated_logs else "",
            )
            # Retrieve session_id from runtime (auto-generated if req.session_id was None)
            final_session_id = getattr(runtime, "_last_session_id", None) or str(req.session_id or "")
            if not final_session_id:
                import uuid as _uuid
                final_session_id = str(_uuid.uuid4())
            done_payload = {
                "answer": answer,
                "session_id": final_session_id,
                "total_steps": len(accumulated_logs),
            }

            # Record new session in agent_sessions table (UI-05 / D-16)
            # Only record when req.session_id is None (new session creation)
            if req.session_id is None:
                from eeagentforge.factory.checkpointer import _conn
                from eeagentforge.factory.sessions import (
                    ensure_sessions_table,
                    insert_session,
                )
                if _conn is not None:
                    await ensure_sessions_table(_conn)
                    await insert_session(_conn, final_session_id, agent_id, req.message)

            yield f"event: done\ndata: {json.dumps(done_payload)}\n\n"

        except Exception as exc:
            import uuid as _uuid
            error_payload = {
                "error": {"code": "stream_error", "message": str(exc)},
                "session_id": str(req.session_id or _uuid.uuid4()),
            }
            yield f"event: error\ndata: {json.dumps(error_payload)}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # prevent nginx buffering SSE
        },
    )


# ---------------------------------------------------------------------------
# GET /agents/{agent_id}/sessions — list conversation sessions (UI-05)
# ---------------------------------------------------------------------------

@router.get("/{agent_id}/sessions")
async def list_agent_sessions(agent_id: str):
    """Return session list for an agent sorted by created_at desc (UI-05, D-16)."""
    try:
        registry.get(agent_id)
    except KeyError:
        return _error_response(404, "agent_not_found", f"Agent '{agent_id}' not registered")

    from eeagentforge.factory.checkpointer import _conn
    from eeagentforge.factory.sessions import list_sessions as _list_sessions, ensure_sessions_table
    if _conn is None:
        return []
    # Ensure table exists (may be None if lifespan was skipped in tests)
    await ensure_sessions_table(_conn)
    sessions = await _list_sessions(_conn, agent_id)
    return sessions


# ---------------------------------------------------------------------------
# DELETE /agents/{agent_id}/sessions/{session_id} — delete session
# ---------------------------------------------------------------------------

@router.delete("/{agent_id}/sessions/{session_id}", status_code=204)
async def delete_agent_session(agent_id: str, session_id: str):
    """Delete a specific conversation session and its checkpoint data. Returns 204 on success."""
    try:
        registry.get(agent_id)
    except KeyError:
        return _error_response(404, "agent_not_found", f"Agent '{agent_id}' not registered")

    from eeagentforge.factory.checkpointer import _conn
    from eeagentforge.factory.sessions import delete_session

    if _conn is None:
        return _error_response(500, "db_unavailable", "Database connection not available")

    deleted = await delete_session(_conn, session_id)
    if not deleted:
        return _error_response(404, "session_not_found", f"Session '{session_id}' not found")
    return None


# ---------------------------------------------------------------------------
# GET /agents/{agent_id}/sessions/{session_id} — session detail (UI-05, D-17)
# ---------------------------------------------------------------------------

@router.get("/{agent_id}/sessions/{session_id}")
async def get_session_detail(agent_id: str, session_id: str, format: Optional[str] = None):
    """Return message history for a specific session from LangGraph checkpoint (D-17).

    Query params:
      format=steps — return detailed step logs (tool names, inputs, observations)
                     reconstructed from LangGraph checkpoint messages.
      (default)   — return flat {role, content} message list.
    """
    try:
        registry.get(agent_id)
    except KeyError:
        return _error_response(404, "agent_not_found", f"Agent '{agent_id}' not registered")

    from eeagentforge.factory import get_checkpointer
    checkpointer = await get_checkpointer()

    if format == "steps":
        from eeagentforge.factory.sessions import get_session_steps
        return await get_session_steps(checkpointer, session_id)

    from eeagentforge.factory.sessions import get_session_messages
    return await get_session_messages(checkpointer, session_id)


# ---------------------------------------------------------------------------
# GET /agents/{agent_id}/memories — list long-term memories (UI-06, D-19)
# ---------------------------------------------------------------------------

@router.get("/{agent_id}/memories")
async def list_agent_memories(agent_id: str):
    """Return mem0 memories for a persistent agent. Returns [] for non-persistent (D-21)."""
    try:
        definition = registry.get(agent_id)
    except KeyError:
        return _error_response(404, "agent_not_found", f"Agent '{agent_id}' not registered")

    # D-21: non-persistent agents return empty list
    if definition.memory.strategy != "persistent":
        return []

    from eeagentforge.memory.manager import get_memory
    import asyncio
    import inspect
    memory = get_memory(definition)
    if memory is None:
        return []

    # mem0 get_all may be sync or async — detect and handle both (Pitfall 7)
    if inspect.iscoroutinefunction(memory.get_all):
        all_memories = await memory.get_all(agent_id=agent_id)
    else:
        loop = asyncio.get_event_loop()
        all_memories = await loop.run_in_executor(
            None, lambda: memory.get_all(agent_id=agent_id)
        )

    # mem0 returns {"results": [...]} or just a list — normalize
    if isinstance(all_memories, dict):
        return all_memories.get("results", [])
    return all_memories if all_memories else []


# ---------------------------------------------------------------------------
# DELETE /agents/{agent_id}/memories/{memory_id} — delete memory (UI-06, D-19)
# ---------------------------------------------------------------------------

@router.delete("/{agent_id}/memories/{memory_id}", status_code=204)
async def delete_agent_memory(agent_id: str, memory_id: str):
    """Delete a specific memory entry for an agent. Returns 204 on success (D-19)."""
    try:
        definition = registry.get(agent_id)
    except KeyError:
        return _error_response(404, "agent_not_found", f"Agent '{agent_id}' not registered")

    if definition.memory.strategy != "persistent":
        return _error_response(
            400, "not_persistent",
            f"Agent '{agent_id}' does not use persistent memory"
        )

    from eeagentforge.memory.manager import get_memory
    import asyncio
    import inspect
    memory = get_memory(definition)
    if memory is None:
        return _error_response(500, "memory_unavailable", "Memory module failed to initialize")

    try:
        if inspect.iscoroutinefunction(memory.delete):
            await memory.delete(memory_id)
        else:
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, memory.delete, memory_id)
    except Exception as exc:
        return _error_response(404, "memory_not_found", str(exc))

    return None
