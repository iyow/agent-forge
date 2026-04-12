# eeagentforge/factory/sessions.py
"""Agent session tracking — stores session metadata in shared checkpointer SQLite DB.

Design (D-16 from 07-CONTEXT.md):
- agent_sessions table co-located in the same .checkpoints/agents.db file as LangGraph state.
- Reuses the shared aiosqlite.Connection (_conn) from checkpointer.py.
- ensure_sessions_table() called in lifespan AFTER await get_checkpointer() so _conn is ready.
- insert_session() called from chat endpoint when a new session_id is generated.
- list_sessions() used by GET /agents/{id}/sessions.
- get_session_messages() reads LangGraph checkpoint state via checkpointer.aget_tuple().

Anti-pattern avoided (Pitfall 3 from 07-RESEARCH.md):
- NEVER call ensure_sessions_table() before get_checkpointer() — _conn is None until then.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


_CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS agent_sessions (
    session_id   TEXT PRIMARY KEY,
    agent_id     TEXT NOT NULL,
    created_at   TEXT NOT NULL,
    last_message TEXT
)
"""


async def ensure_sessions_table(conn: Any) -> None:
    """Create agent_sessions table if not exists.

    Must be called AFTER get_checkpointer() so conn is not None.

    Args:
        conn: The shared aiosqlite.Connection from checkpointer._conn.
    """
    await conn.execute(_CREATE_TABLE_SQL)
    await conn.commit()


async def insert_session(
    conn: Any,
    session_id: str,
    agent_id: str,
    message: str,
) -> None:
    """Record a new session in agent_sessions table.

    Uses INSERT OR IGNORE so duplicate session_ids are silently skipped.
    created_at is set to current UTC ISO8601 timestamp on first insert.

    Args:
        conn: The shared aiosqlite.Connection.
        session_id: LangGraph thread_id for this session.
        agent_id: The agent this session belongs to.
        message: The first user message (stored as last_message preview).
    """
    created_at = datetime.now(timezone.utc).isoformat()
    await conn.execute(
        "INSERT OR IGNORE INTO agent_sessions "
        "(session_id, agent_id, created_at, last_message) VALUES (?, ?, ?, ?)",
        (session_id, agent_id, created_at, message[:200]),  # cap preview at 200 chars
    )
    await conn.commit()


async def list_sessions(conn: Any, agent_id: str) -> list[dict]:
    """Return session summaries for an agent, sorted newest-first.

    Args:
        conn: The shared aiosqlite.Connection.
        agent_id: Filter sessions by this agent.

    Returns:
        List of dicts with keys: session_id, created_at, last_message_preview.
    """
    async with conn.execute(
        "SELECT session_id, created_at, last_message "
        "FROM agent_sessions WHERE agent_id = ? ORDER BY created_at DESC",
        (agent_id,),
    ) as cursor:
        rows = await cursor.fetchall()
    return [
        {
            "session_id": row[0],
            "created_at": row[1],
            "last_message_preview": row[2] or "",
        }
        for row in rows
    ]


async def delete_session(conn: Any, session_id: str) -> bool:
    """Delete a session from agent_sessions table and LangGraph checkpoint tables.

    Args:
        conn: The shared aiosqlite.Connection.
        session_id: The session (thread_id) to delete.

    Returns:
        True if a row was deleted from agent_sessions, False if not found.
    """
    cursor = await conn.execute(
        "DELETE FROM agent_sessions WHERE session_id = ?",
        (session_id,),
    )
    deleted = cursor.rowcount > 0

    # Also clean up LangGraph checkpoint data (same SQLite DB)
    for table in ("checkpoints", "checkpoint_writes", "checkpoint_blobs"):
        try:
            await conn.execute(
                f"DELETE FROM {table} WHERE thread_id = ?",  # noqa: S608
                (session_id,),
            )
        except Exception:
            pass  # table may not exist yet

    await conn.commit()
    return deleted


async def get_session_messages(checkpointer: Any, session_id: str) -> list[dict]:
    """Retrieve message history for a session from LangGraph checkpoint state.

    Uses checkpointer.aget_tuple() to read the full checkpoint for the given thread_id.
    Extracts the messages list from channel_values.

    Args:
        checkpointer: The AsyncSqliteSaver returned by get_checkpointer().
        session_id: The LangGraph thread_id (= session_id from chat endpoint).

    Returns:
        List of dicts with keys: role ('user' | 'assistant'), content (str).
        Returns [] if session_id not found in checkpointer.
    """
    config = {"configurable": {"thread_id": session_id}}
    try:
        checkpoint_tuple = await checkpointer.aget_tuple(config)
    except Exception:
        return []

    if checkpoint_tuple is None:
        return []

    state = checkpoint_tuple.checkpoint.get("channel_values", {})
    messages = state.get("messages", [])

    result = []
    for msg in messages:
        # LangChain message type: HumanMessage.type == "human", AIMessage.type == "ai"
        msg_type = getattr(msg, "type", None)
        role = "user" if msg_type == "human" else "assistant"
        content = msg.content if isinstance(msg.content, str) else str(msg.content)
        result.append({"role": role, "content": content})

    return result


def _extract_text_content(content: Any) -> str:
    """Extract text from LangChain message content (handles Claude's list format)."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        text_parts = []
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text":
                text_parts.append(block.get("text", ""))
            elif isinstance(block, str):
                text_parts.append(block)
        return "\n".join(text_parts)
    return str(content)


async def get_session_steps(checkpointer: Any, session_id: str) -> list[dict]:
    """Retrieve detailed step logs for a session from LangGraph checkpoint state.

    Reconstructs StepLog-like objects from the checkpoint message sequence:
    - HumanMessage → {type: "user", content: ...}
    - AIMessage with tool_calls → {type: "step", tool_name: ..., tool_input: ..., ...}
    - AIMessage without tool_calls → {type: "step", tool_name: null, ...} (final answer)
    - ToolMessage → consumed as observation for the preceding step

    Args:
        checkpointer: The AsyncSqliteSaver returned by get_checkpointer().
        session_id: The LangGraph thread_id.

    Returns:
        List of dicts, each with a "type" field ("user" or "step").
        Returns [] if session_id not found.
    """
    config = {"configurable": {"thread_id": session_id}}
    try:
        checkpoint_tuple = await checkpointer.aget_tuple(config)
    except Exception:
        return []

    if checkpoint_tuple is None:
        return []

    state = checkpoint_tuple.checkpoint.get("channel_values", {})
    messages = state.get("messages", [])

    result: list[dict] = []
    step_num = 0

    for i, msg in enumerate(messages):
        msg_type = getattr(msg, "type", None)

        if msg_type == "human":
            result.append({
                "type": "user",
                "content": _extract_text_content(msg.content),
            })
        elif msg_type == "ai":
            step_num += 1
            tool_calls = getattr(msg, "tool_calls", [])
            tool_name = tool_calls[0]["name"] if tool_calls else None
            tool_input = tool_calls[0]["args"] if tool_calls else None

            # Look ahead for ToolMessage observation
            observation = None
            if i + 1 < len(messages):
                next_msg = messages[i + 1]
                if getattr(next_msg, "type", None) == "tool":
                    observation = _extract_text_content(next_msg.content)

            result.append({
                "type": "step",
                "step": step_num,
                "reasoning": _extract_text_content(msg.content),
                "tool_name": tool_name,
                "tool_input": tool_input,
                "observation": observation,
                "duration_ms": 0,
                "timestamp": "",
            })
        # ToolMessage is consumed as observation by the preceding AIMessage — skip

    return result
