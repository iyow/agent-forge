"""Tests for YAML loading via AgentDefinition.from_yaml().

All tests are RED until eeagentforge/config/loader.py is implemented (Plan 02).
"""
import pytest
from pathlib import Path
from eeagentforge.config.models import AgentDefinition


def test_minimal_yaml_loads(minimal_yaml: Path) -> None:
    """CONFIG-01: Minimal YAML (model field only) loads into AgentDefinition without error."""
    agent = AgentDefinition.from_yaml(minimal_yaml)
    assert agent.model == "anthropic/claude-opus-4-6"
    assert agent.agent_id == "minimal"  # derived from filename stem
    assert agent.system_prompt == "You are a helpful assistant."
    assert agent.tools == []
    assert agent.max_steps == 25


def test_full_yaml_loads(full_yaml: Path) -> None:
    """CONFIG-01: Full YAML with all fields loads correctly."""
    agent = AgentDefinition.from_yaml(full_yaml)
    assert agent.model == "anthropic/claude-opus-4-6"
    assert agent.agent_id == "research-agent-v1"
    assert agent.name == "Research Agent"
    assert agent.memory.strategy == "persistent"
    assert "web_search" in agent.tools


def test_agent_id_derived_from_filename(tmp_path: Path) -> None:
    """CONFIG-01: agent_id is auto-derived from filename stem when not in YAML."""
    f = tmp_path / "my-custom-agent.yaml"
    f.write_text("model: openai/gpt-4o\n")
    agent = AgentDefinition.from_yaml(f)
    assert agent.agent_id == "my-custom-agent"


def test_empty_yaml_error(empty_yaml: Path) -> None:
    """CONFIG-02: Empty YAML raises ValueError with clear message about missing model."""
    with pytest.raises(ValueError) as exc_info:
        AgentDefinition.from_yaml(empty_yaml)
    error_msg = str(exc_info.value).lower()
    assert "model" in error_msg or "required" in error_msg or "config" in error_msg


def test_invalid_prefix_raises_readable_error(invalid_prefix_yaml: Path) -> None:
    """CONFIG-02/CONFIG-04: Invalid provider prefix raises ValueError with human-readable message."""
    with pytest.raises(ValueError) as exc_info:
        AgentDefinition.from_yaml(invalid_prefix_yaml)
    error_msg = str(exc_info.value)
    # Must point to the field and show valid options
    assert "config.model" in error_msg or "model" in error_msg
    assert "azure" in error_msg or "invalid" in error_msg.lower()
