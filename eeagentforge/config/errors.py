# eeagentforge/config/errors.py
"""Human-readable error formatting for Pydantic ValidationError."""
from __future__ import annotations

from pydantic import ValidationError


def format_validation_errors(exc: ValidationError) -> str:
    """Convert Pydantic ValidationError into human-readable field-path messages.

    Output format (one line per error):
        config.model: invalid provider prefix 'azure/' — valid: anthropic, openai, google, ollama
        config.memory.strategy: Input should be 'none', 'session_only' or 'persistent'

    Args:
        exc: A Pydantic v2 ValidationError instance.

    Returns:
        Multi-line string with one "config.field.path: message" entry per error.
    """
    lines: list[str] = []
    for error in exc.errors(include_url=False):
        loc = error.get("loc", ())
        field_path = "config." + ".".join(str(p) for p in loc) if loc else "config"
        message = error.get("msg", "validation error")
        lines.append(f"{field_path}: {message}")
    return "\n".join(lines)
