# eeagentforge/memory/__init__.py
"""Memory module for eeAgentForge.

Provides the get_memory() factory function and TOP_K constant.
Only 'persistent' strategy agents receive an AsyncMemory instance.
'none' and 'session_only' strategies return None — no mem0 involvement.

Pattern mirrors eeagentforge.providers: lazy imports, factory function,
no global singleton (each AgentRuntime gets its own AsyncMemory instance).
"""
from eeagentforge.memory.manager import TOP_K, get_memory

__all__ = ["get_memory", "TOP_K"]
