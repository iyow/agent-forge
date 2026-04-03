# eeagentforge/runtime/__init__.py
"""Public API for the eeAgentForge runtime module.

Consumers import:
    from eeagentforge.runtime import AgentRuntime
    from eeagentforge.runtime import StepLog  # for type hints in Phase 6

Phase 4 will add memory-aware runtime here without breaking this import path.
"""
from eeagentforge.runtime.agent import AgentRuntime
from eeagentforge.runtime.state import StepLog

__all__ = ["AgentRuntime", "StepLog"]
