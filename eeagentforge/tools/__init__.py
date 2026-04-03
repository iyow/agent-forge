# eeagentforge/tools/__init__.py
"""Public tool registry singleton with built-in tools pre-registered.

Usage:
    from eeagentforge.tools import registry
    tools = registry.get_tools_for_agent(["echo", "calculator"])

The module-level `registry` singleton has echo and calculator registered
immediately when this module is imported.
"""
from eeagentforge.tools.registry import ToolRegistry
from eeagentforge.tools.builtin.echo import echo
from eeagentforge.tools.builtin.calculator import calculator

# Module-level singleton. Built-ins are registered immediately below.
registry = ToolRegistry()
registry._tools["echo"] = echo
registry._tools["calculator"] = calculator

__all__ = ["ToolRegistry", "registry"]
