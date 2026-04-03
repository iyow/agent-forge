# eeagentforge/factory/__init__.py
"""Agent Factory public API.

This module exposes the complete Phase 5 factory abstraction:
- AgentFactory.build() — create AgentRuntime from YAML path
- AgentRegistry — catalog of registered agents
- registry — module-level singleton (same pattern as eeagentforge.tools.registry)
- get_checkpointer — async factory for the shared AsyncSqliteSaver singleton

Usage:
    from eeagentforge.factory import AgentFactory, registry, get_checkpointer

    # Register all agents at startup
    registry.scan_dir("agents/")

    # Create and run an agent
    runtime = AgentFactory.build("agents/research.yaml")
    answer, logs, session_id = await runtime.arun([HumanMessage(content="...")])
"""
from eeagentforge.factory.factory import AgentFactory
from eeagentforge.factory.agent_registry import AgentRegistry, registry
from eeagentforge.factory.checkpointer import get_checkpointer
from eeagentforge.factory.sessions import ensure_sessions_table, insert_session

__all__ = [
    "AgentFactory",
    "AgentRegistry",
    "registry",
    "get_checkpointer",
    "ensure_sessions_table",
    "insert_session",
]
