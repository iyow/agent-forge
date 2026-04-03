# eeagentforge/config/__init__.py
"""Public API for the eeAgentForge config subsystem.

Downstream phases should import from here:
    from eeagentforge.config import AgentDefinition, MemoryConfig, load_agent_config

Not from submodules directly (to allow internal refactoring without API breakage).
"""
from eeagentforge.config.errors import format_validation_errors
from eeagentforge.config.loader import load_agent_config
from eeagentforge.config.models import AgentDefinition, MemoryConfig, VALID_PREFIXES

__all__ = [
    "AgentDefinition",
    "MemoryConfig",
    "VALID_PREFIXES",
    "load_agent_config",
    "format_validation_errors",
]
