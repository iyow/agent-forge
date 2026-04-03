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
