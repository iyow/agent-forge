# eeagentforge/factory/agent_registry.py
"""AgentRegistry — global singleton catalog of registered AgentDefinitions.

Design decisions (from 05-CONTEXT.md):
- D-08: AgentRegistry exposes register(), scan_dir(), get(), list_all(), unregister().
- D-09: Registry stores only AgentDefinition — no AgentRuntime. Factory creates runtime on demand.
- D-10: list_all() returns list[AgentDefinition]. No new AgentSummary type.

Module-level singleton pattern mirrors eeagentforge/tools/__init__.py.

Usage:
    from eeagentforge.factory import registry

    registry.scan_dir("agents/")           # bulk register all .yaml files
    registry.register("agents/echo.yaml")  # explicit single register
    defn = registry.get("echo-agent")      # lookup by agent_id
    all_agents = registry.list_all()       # list all AgentDefinitions
    registry.unregister("echo-agent")      # remove (Phase 6 DELETE /agents/{id})

Test isolation:
    Each test that exercises AgentRegistry should instantiate a fresh AgentRegistry()
    directly — do NOT import and mutate the module-level `registry` singleton in tests.
    This avoids test state bleed (Pitfall 4 in 05-RESEARCH.md).
"""
from __future__ import annotations

import glob
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from eeagentforge.config.models import AgentDefinition


class AgentRegistry:
    """Catalog of registered AgentDefinitions, keyed by agent_id.

    Thread-safety: Not thread-safe. v1 single-user scope; Phase 6 does not use threads.
    """

    def __init__(self) -> None:
        self._agents: dict[str, "AgentDefinition"] = {}

    def register(self, yaml_path: str) -> "AgentDefinition":
        """Load YAML, validate schema, and store AgentDefinition by agent_id.

        Args:
            yaml_path: Path to .yaml config file.

        Returns:
            The validated AgentDefinition that was stored.

        Raises:
            FileNotFoundError: If yaml_path does not exist.
            ValueError: If YAML schema is invalid.
        """
        from eeagentforge.config.models import AgentDefinition  # lazy import

        definition = AgentDefinition.from_yaml(yaml_path)
        self._agents[definition.agent_id] = definition
        return definition

    def scan_dir(self, agents_dir: str) -> list["AgentDefinition"]:
        """Bulk register all .yaml files in a directory.

        Loops over register() for each file. Files that fail validation are
        skipped silently (logged to stderr) to allow partial directory loading.

        Args:
            agents_dir: Directory path containing .yaml agent config files.

        Returns:
            List of AgentDefinitions successfully registered.
        """
        import sys

        paths = sorted(glob.glob(str(Path(agents_dir) / "*.yaml")))
        registered = []
        for path in paths:
            try:
                registered.append(self.register(path))
            except (FileNotFoundError, ValueError) as exc:
                print(f"Warning: skipping {path}: {exc}", file=sys.stderr)
        return registered

    def get(self, agent_id: str) -> "AgentDefinition":
        """Retrieve a registered AgentDefinition by agent_id.

        Args:
            agent_id: The agent_id field from the YAML config.

        Returns:
            The AgentDefinition.

        Raises:
            KeyError: If agent_id is not registered.
        """
        if agent_id not in self._agents:
            raise KeyError(f"Agent '{agent_id}' not registered")
        return self._agents[agent_id]

    def list_all(self) -> list["AgentDefinition"]:
        """Return all registered AgentDefinitions.

        Returns:
            List of AgentDefinitions in registration order. Empty list if none registered.
        """
        return list(self._agents.values())

    def unregister(self, agent_id: str) -> None:
        """Remove an agent from the registry.

        No-op if agent_id is not registered (safe to call even if not present).

        Args:
            agent_id: The agent_id to remove.
        """
        self._agents.pop(agent_id, None)


# Module-level singleton — mirrors eeagentforge/tools/__init__.py pattern.
# Import with: from eeagentforge.factory import registry
registry = AgentRegistry()
