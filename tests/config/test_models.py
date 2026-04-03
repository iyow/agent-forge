"""Unit tests for AgentDefinition and MemoryConfig Pydantic models.

All tests are RED until eeagentforge/config/models.py is implemented (Plan 02).
"""
import pytest
from eeagentforge.config.models import AgentDefinition, MemoryConfig


def test_all_providers_accepted() -> None:
    """CONFIG-04: All four valid provider prefixes must be accepted."""
    for prefix in ["anthropic/claude-opus-4-6", "openai/gpt-4o", "google/gemini-pro", "ollama/llama3"]:
        agent = AgentDefinition(model=prefix)
        assert agent.model == prefix


def test_unknown_provider_rejected() -> None:
    """CONFIG-04: Unknown provider prefix must raise ValueError with readable message."""
    with pytest.raises((ValueError, Exception)) as exc_info:
        AgentDefinition(model="azure/gpt-4")
    assert "azure" in str(exc_info.value).lower() or "invalid" in str(exc_info.value).lower()


def test_extra_field_rejected() -> None:
    """CONFIG-02: Unknown fields must raise an error (extra='forbid')."""
    with pytest.raises((ValueError, Exception)):
        AgentDefinition(model="anthropic/claude-opus-4-6", unknown_field="oops")


def test_json_schema_generated() -> None:
    """CONFIG-03: model_json_schema() must return a dict with model and properties."""
    schema = AgentDefinition.model_json_schema()
    assert isinstance(schema, dict)
    assert "properties" in schema
    assert "model" in schema["properties"]


def test_tools_list_stored() -> None:
    """CONFIG-05: tools field stores a list of strings."""
    agent = AgentDefinition(model="anthropic/claude-opus-4-6", tools=["web_search", "code_interpreter"])
    assert agent.tools == ["web_search", "code_interpreter"]


def test_tools_default_empty() -> None:
    """CONFIG-05: Default tools is empty list when not specified."""
    agent = AgentDefinition(model="anthropic/claude-opus-4-6")
    assert agent.tools == []


def test_memory_strategy_values() -> None:
    """CONFIG-06: memory.strategy accepts none, session_only, persistent."""
    for strategy in ["none", "session_only", "persistent"]:
        mem = MemoryConfig(strategy=strategy)  # type: ignore[arg-type]
        assert mem.strategy == strategy


def test_memory_strategy_invalid() -> None:
    """CONFIG-06: Invalid memory strategy raises an error."""
    with pytest.raises((ValueError, Exception)):
        MemoryConfig(strategy="forever")  # type: ignore[arg-type]


def test_memory_defaults() -> None:
    """CONFIG-06: Default memory strategy is session_only."""
    mem = MemoryConfig()
    assert mem.strategy == "session_only"
    assert mem.vector_store == "chroma"
    assert mem.extraction_model is None
    assert mem.embedder is None


# ---------------------------------------------------------------------------
# Phase 6: from_yaml_string() tests (RED until Plan 02 adds the method)
# ---------------------------------------------------------------------------

def test_from_yaml_string_valid() -> None:
    """from_yaml_string() parses valid YAML string and returns AgentDefinition."""
    yaml_str = (
        "agent_id: t\n"
        "name: T\n"
        "model: anthropic/claude-haiku-3\n"
        "system_prompt: hi\n"
    )
    definition = AgentDefinition.from_yaml_string(yaml_str)
    assert definition.agent_id == "t"
    assert definition.model == "anthropic/claude-haiku-3"


def test_from_yaml_string_invalid_raises_valueerror() -> None:
    """from_yaml_string() raises ValueError for invalid YAML syntax."""
    with pytest.raises(ValueError):
        AgentDefinition.from_yaml_string("}{bad yaml{{")


def test_from_yaml_string_non_mapping_raises_valueerror() -> None:
    """from_yaml_string() raises ValueError when YAML is not a dict."""
    with pytest.raises(ValueError):
        AgentDefinition.from_yaml_string("- item1\n- item2\n")


def test_from_yaml_string_missing_required_field_raises_valueerror() -> None:
    """from_yaml_string() raises ValueError when required 'model' field is missing."""
    with pytest.raises(ValueError):
        AgentDefinition.from_yaml_string("agent_id: x\nname: X\nsystem_prompt: hi\n")
