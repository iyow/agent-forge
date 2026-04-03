# eeagentforge/config/loader.py
"""Standalone YAML loader function for AgentDefinition.

Provides load_agent_config() as a module-level function — an alternative call style
to AgentDefinition.from_yaml() for callers that prefer functional style.

Both AgentDefinition.from_yaml(path) and load_agent_config(path) return identical results.
"""
from __future__ import annotations

from pathlib import Path

from eeagentforge.config.models import AgentDefinition


def load_agent_config(path: Path | str, *, agent_id: str = "") -> AgentDefinition:
    """Load and validate an AgentDefinition from a YAML file.

    Thin wrapper over AgentDefinition.from_yaml(). Exists to provide a
    functional call style: load_agent_config("agents/research.yaml")

    Args:
        path: Path to the YAML config file.
        agent_id: Override for agent_id. If not provided, derived from filename stem.

    Returns:
        Validated AgentDefinition instance.

    Raises:
        FileNotFoundError: If path does not exist.
        ValueError: If YAML is malformed or fails schema validation.
                    Message is human-readable (field-path format).
    """
    return AgentDefinition.from_yaml(path, agent_id=agent_id)
