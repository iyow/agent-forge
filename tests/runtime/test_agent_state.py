# tests/runtime/test_agent_state.py
"""Tests for AgentState TypedDict shape — verifies state contract before nodes use it."""
import pytest

from eeagentforge.runtime.state import AgentState


def test_agent_state_has_messages_key():
    """AgentState must have a 'messages' key (list with add_messages reducer)."""
    assert "messages" in AgentState.__annotations__


def test_agent_state_has_steps_key():
    """AgentState must have a 'steps' key (int counter)."""
    assert "steps" in AgentState.__annotations__


def test_agent_state_has_logs_key():
    """AgentState must have a 'logs' key (list of StepLog)."""
    assert "logs" in AgentState.__annotations__


def test_agent_state_field_count():
    """AgentState must have exactly 3 fields — hard cap from PITFALLS.md is 12; 3 is optimal."""
    assert len(AgentState.__annotations__) == 3
