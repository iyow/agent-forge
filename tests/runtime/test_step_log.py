# tests/runtime/test_step_log.py
"""Tests for StepLog dataclass — covers RUNTIME-05.

StepLog must have exactly 8 fields:
  step, reasoning, tool_name, tool_input, observation, timestamp, token_count, duration_ms
"""
import dataclasses
from datetime import datetime, timezone

import pytest

from eeagentforge.runtime.state import StepLog


def test_step_log_has_required_fields():
    """StepLog must expose all 8 fields per D-13."""
    fields = {f.name for f in dataclasses.fields(StepLog)}
    required = {"step", "reasoning", "tool_name", "tool_input", "observation",
                "timestamp", "token_count", "duration_ms"}
    assert required == fields


def test_step_log_minimal_construction():
    """StepLog can be constructed with only step + reasoning (all others have defaults)."""
    log = StepLog(step=1, reasoning="I need to think.")
    assert log.step == 1
    assert log.reasoning == "I need to think."
    assert log.tool_name is None
    assert log.tool_input is None
    assert log.observation is None
    assert log.token_count is None
    assert isinstance(log.timestamp, datetime)
    assert log.duration_ms == 0.0


def test_step_log_full_construction():
    """StepLog stores all 8 fields correctly when all are provided."""
    ts = datetime.now(timezone.utc)
    log = StepLog(
        step=2,
        reasoning="Calling echo.",
        tool_name="echo",
        tool_input={"text": "hello"},
        observation="hello",
        timestamp=ts,
        token_count=42,
        duration_ms=123.4,
    )
    assert log.step == 2
    assert log.tool_name == "echo"
    assert log.tool_input == {"text": "hello"}
    assert log.observation == "hello"
    assert log.token_count == 42
    assert log.duration_ms == 123.4


def test_step_log_timestamp_defaults_to_utc_now():
    """Default timestamp is a timezone-aware UTC datetime."""
    before = datetime.now(timezone.utc)
    log = StepLog(step=1, reasoning="x")
    after = datetime.now(timezone.utc)
    assert before <= log.timestamp <= after
    assert log.timestamp.tzinfo is not None


def test_step_log_is_dataclass():
    """StepLog must be a dataclass (not a Pydantic model or plain class)."""
    assert dataclasses.is_dataclass(StepLog)
    assert not isinstance(StepLog, type(None))
