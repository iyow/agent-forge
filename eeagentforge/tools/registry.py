# eeagentforge/tools/registry.py
"""ToolRegistry — decorator-based tool registration with YAML whitelist enforcement.

Usage:
    from eeagentforge.tools.registry import ToolRegistry
    registry = ToolRegistry()

    @registry.tool(name="my_tool", description="Does something.")
    async def my_tool(query: str) -> str:
        return query

    tools = registry.get_tools_for_agent(whitelist=["my_tool"])
    # tools["my_tool"] is a BaseTool instance
"""
from __future__ import annotations

from langchain_core.tools import BaseTool, tool as lc_tool


class ToolRegistry:
    """Registry mapping tool names to LangChain BaseTool instances.

    Design decisions (from CONTEXT.md):
    - D-05: Decorator API: @registry.tool(name=..., description=...)
    - D-06: Schema auto-inferred from function type annotations via @tool decorator
    - D-07: Internally stores dict[str, BaseTool]; produces BaseTool list for bind_tools()
    - D-08: get_tools_for_agent() enforces whitelist; raises ValueError for unknown names

    Singleton pattern: tools/__init__.py exports a module-level `registry` instance.
    Tests should use fresh ToolRegistry() instances to avoid state bleed between tests.
    """

    def __init__(self) -> None:
        self._tools: dict[str, BaseTool] = {}

    def tool(self, *, name: str, description: str):
        """Decorator factory: wrap an async function as a named BaseTool.

        Args:
            name: The tool's identifier (must match YAML whitelist entries).
            description: Human-readable description injected into LLM tool schema.

        Returns:
            Decorator that registers the function and returns the BaseTool.
        """
        def decorator(fn):
            wrapped = lc_tool(name_or_callable=fn, description=description)
            self._tools[name] = wrapped
            return wrapped
        return decorator

    def get_tools_for_agent(self, whitelist: list[str]) -> dict[str, BaseTool]:
        """Return only the tools in whitelist as a name -> BaseTool mapping.

        Args:
            whitelist: List of tool names from AgentDefinition.tools.

        Returns:
            Dict of {name: BaseTool} for each name in whitelist.

        Raises:
            ValueError: If any name in whitelist is not registered.
                        Message includes "Unknown tools" and the set of unknown names.
        """
        unknown = set(whitelist) - set(self._tools)
        if unknown:
            raise ValueError(
                f"Unknown tools in YAML whitelist: {unknown}. "
                f"Registered tools: {sorted(self._tools.keys())}"
            )
        return {name: self._tools[name] for name in whitelist}
