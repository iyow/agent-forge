# tests/tools/conftest.py
"""Fixtures for tool tests.

fresh_registry: a new ToolRegistry instance per test — avoids singleton state bleed.
"""
import pytest
from eeagentforge.tools.registry import ToolRegistry


@pytest.fixture
def fresh_registry() -> ToolRegistry:
    """Return a new ToolRegistry instance (not the module-level singleton)."""
    return ToolRegistry()
