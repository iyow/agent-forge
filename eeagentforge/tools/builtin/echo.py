# eeagentforge/tools/builtin/echo.py
"""Built-in echo tool — returns input text unchanged.

Used as a smoke test for the tool call path in CI. No network calls, deterministic.
Registered in the default registry via tools/__init__.py import.
"""
from langchain_core.tools import tool


@tool
async def echo(text: str) -> str:
    """Returns the input text unchanged. Useful for testing the tool call path."""
    return text
