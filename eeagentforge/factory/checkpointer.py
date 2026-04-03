# eeagentforge/factory/checkpointer.py
"""Lazy global AsyncSqliteSaver singleton for session state persistence.

Design decisions (from 05-CONTEXT.md / 05-RESEARCH.md):
- D-11: Default SQLite path is '.checkpoints/agents.db'; overridable via CHECKPOINTS_DB_PATH env var.
- D-12: All agents and sessions share one DB file; LangGraph isolates by thread_id.
- D-13: Lifecycle is a lazy global singleton — single aiosqlite.Connection shared across
        all AgentRuntime instances. Connection is held open for the process lifetime.

Pattern rationale:
- from_conn_string() is @asynccontextmanager — it closes the connection on context exit,
  making it unusable across multiple arun() calls (Pitfall 3 in 05-RESEARCH.md).
- Direct constructor + setup() is singleton-friendly and server-process-safe.
- Call setup() exactly once at initialization (idempotent but acquires lock on each call).

Test injection:
- Tests pass MemorySaver() directly to AgentFactory.build(checkpointer=...).
- get_checkpointer() is NEVER called in tests.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

_saver: Any = None
_conn: Any = None


async def get_checkpointer() -> Any:
    """Return the shared AsyncSqliteSaver singleton, initializing it on first call.

    Creates the .checkpoints/ directory if it does not exist.
    Calls saver.setup() once to create the checkpoints and writes tables (WAL mode).

    Returns:
        AsyncSqliteSaver instance backed by a persistent aiosqlite connection.

    Environment:
        CHECKPOINTS_DB_PATH: Override the default '.checkpoints/agents.db' path.
    """
    global _saver, _conn
    if _saver is not None:
        return _saver

    import aiosqlite  # lazy import — only needed in production path
    from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver  # noqa: PLC0415

    db_path = os.environ.get("CHECKPOINTS_DB_PATH", ".checkpoints/agents.db")
    # Auto-create parent directory (thread-safe, no-op if already exists)
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    _conn = await aiosqlite.connect(db_path)
    _saver = AsyncSqliteSaver(_conn)
    # Must call setup() before first use — creates checkpoints + writes tables in WAL mode
    await _saver.setup()

    return _saver
