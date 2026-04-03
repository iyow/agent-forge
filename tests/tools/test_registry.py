# tests/tools/test_registry.py
"""Tests for ToolRegistry — covers TOOLS-01 and TOOLS-03."""
import pytest
from langchain_core.tools import BaseTool

from eeagentforge.tools.registry import ToolRegistry


def test_registry_register_and_get(fresh_registry):
    """TOOLS-01: Registering a tool makes it retrievable by name."""
    @fresh_registry.tool(name="my_tool", description="A test tool.")
    async def my_tool(x: str) -> str:
        """Does something."""
        return x

    tools = fresh_registry.get_tools_for_agent(whitelist=["my_tool"])
    assert "my_tool" in tools


def test_registry_returns_base_tool_instances(fresh_registry):
    """TOOLS-03: Registered tool must be a BaseTool instance."""
    @fresh_registry.tool(name="typed_tool", description="Has a type.")
    async def typed_tool(value: int) -> str:
        """Returns string."""
        return str(value)

    tools = fresh_registry.get_tools_for_agent(whitelist=["typed_tool"])
    assert isinstance(tools["typed_tool"], BaseTool)


def test_registry_unknown_tool_raises_value_error(fresh_registry):
    """TOOLS-01: Requesting an unregistered tool name raises ValueError (D-08)."""
    with pytest.raises(ValueError, match="Unknown tools"):
        fresh_registry.get_tools_for_agent(whitelist=["nonexistent"])


def test_registry_whitelist_filters_correctly(fresh_registry):
    """TOOLS-01: get_tools_for_agent returns only whitelisted subset."""
    @fresh_registry.tool(name="tool_a", description="A")
    async def tool_a(x: str) -> str:
        return x

    @fresh_registry.tool(name="tool_b", description="B")
    async def tool_b(x: str) -> str:
        return x

    tools = fresh_registry.get_tools_for_agent(whitelist=["tool_a"])
    assert "tool_a" in tools
    assert "tool_b" not in tools


def test_tool_has_standard_interface(fresh_registry):
    """TOOLS-03: BaseTool must expose name, description, args_schema, ainvoke."""
    @fresh_registry.tool(name="iface_tool", description="Interface test.")
    async def iface_tool(query: str) -> str:
        """Searches for query."""
        return query

    t = fresh_registry.get_tools_for_agent(whitelist=["iface_tool"])["iface_tool"]
    assert hasattr(t, "name")
    assert hasattr(t, "description")
    assert hasattr(t, "args_schema")
    assert callable(getattr(t, "ainvoke", None))
