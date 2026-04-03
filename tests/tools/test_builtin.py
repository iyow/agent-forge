# tests/tools/test_builtin.py
"""Tests for built-in tools echo and calculator — covers TOOLS-02."""
import pytest

from eeagentforge.tools.builtin.echo import echo
from eeagentforge.tools.builtin.calculator import calculator


async def test_echo_returns_input_unchanged():
    """TOOLS-02: echo must return its text input unchanged."""
    result = await echo.ainvoke({"text": "hello world"})
    assert result == "hello world"


async def test_echo_returns_empty_string_for_empty_input():
    """TOOLS-02: echo handles empty string input."""
    result = await echo.ainvoke({"text": ""})
    assert result == ""


async def test_calculator_basic_arithmetic():
    """TOOLS-02: calculator evaluates simple arithmetic expressions."""
    result = await calculator.ainvoke({"expression": "2 + 2"})
    assert result == "4"


async def test_calculator_multi_operator():
    """TOOLS-02: calculator handles multi-operator expressions."""
    result = await calculator.ainvoke({"expression": "10 * 3 - 5"})
    assert result == "25"


async def test_calculator_float_result():
    """TOOLS-02: calculator handles division producing floats."""
    result = await calculator.ainvoke({"expression": "7 / 2"})
    assert result == "3.5"


async def test_calculator_rejects_non_arithmetic():
    """TOOLS-02: calculator rejects expressions with non-arithmetic operations."""
    result = await calculator.ainvoke({"expression": "__import__('os').system('ls')"})
    assert "error" in result.lower()


async def test_echo_is_base_tool():
    """TOOLS-03: echo must be a BaseTool instance."""
    from langchain_core.tools import BaseTool
    assert isinstance(echo, BaseTool)


async def test_calculator_is_base_tool():
    """TOOLS-03: calculator must be a BaseTool instance."""
    from langchain_core.tools import BaseTool
    assert isinstance(calculator, BaseTool)
