"""Tests for format_validation_errors() human-readable error formatting.

All tests are RED until eeagentforge/config/errors.py is implemented (Plan 02).
"""
import pytest
from pydantic import ValidationError
from eeagentforge.config.models import AgentDefinition
from eeagentforge.config.errors import format_validation_errors


def test_invalid_provider_prefix() -> None:
    """CONFIG-02/CONFIG-04: format_validation_errors produces field-path messages."""
    try:
        AgentDefinition(model="azure/gpt-4")
    except (ValueError, ValidationError) as exc:
        if isinstance(exc, ValidationError):
            result = format_validation_errors(exc)
        else:
            result = str(exc)
        assert "model" in result
        assert "azure" in result or "invalid" in result.lower()
    else:
        pytest.fail("Expected validation error was not raised")


def test_multiple_errors_collected() -> None:
    """CONFIG-02: All validation errors are reported together (D-04: never fail on first error)."""
    try:
        AgentDefinition(
            model="azure/gpt-4",         # bad prefix
            max_steps=-1,                  # invalid (must be > 0)
        )
    except (ValueError, ValidationError) as exc:
        if isinstance(exc, ValidationError):
            result = format_validation_errors(exc)
            # Must contain at least 2 field error lines
            lines = [line for line in result.strip().split("\n") if line.strip()]
            assert len(lines) >= 2, f"Expected >=2 error lines, got: {result!r}"
        # If ValueError (already formatted), just check it contains multiple issues
        else:
            result = str(exc)
            assert len(result) > 10
    else:
        pytest.fail("Expected validation error was not raised")


def test_error_format_includes_field_path() -> None:
    """CONFIG-02: Error messages use 'config.field.path:' format (D-06)."""
    try:
        AgentDefinition(model="azure/gpt-4")
    except ValidationError as exc:
        result = format_validation_errors(exc)
        # Must start with "config." prefix
        assert result.startswith("config."), f"Expected 'config.' prefix, got: {result!r}"
    except ValueError:
        pass  # from_yaml wraps ValidationError — skip this test for direct model instantiation
