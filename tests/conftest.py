import pytest
from pathlib import Path


@pytest.fixture
def minimal_yaml(tmp_path: Path) -> Path:
    """Minimal valid YAML — only the required `model` field."""
    f = tmp_path / "minimal.yaml"
    f.write_text("model: anthropic/claude-opus-4-6\n")
    return f


@pytest.fixture
def full_yaml(tmp_path: Path) -> Path:
    """Full YAML with all fields populated."""
    f = tmp_path / "research-agent.yaml"
    f.write_text(
        'schema_version: "1.0"\n'
        "agent_id: research-agent-v1\n"
        "name: Research Agent\n"
        "model: anthropic/claude-opus-4-6\n"
        "system_prompt: |\n"
        "  You are a research agent.\n"
        "tools:\n"
        "  - web_search\n"
        "memory:\n"
        "  strategy: persistent\n"
        "  vector_store: chroma\n"
        "max_steps: 25\n"
    )
    return f


@pytest.fixture
def invalid_prefix_yaml(tmp_path: Path) -> Path:
    """YAML with an invalid provider prefix."""
    f = tmp_path / "bad-agent.yaml"
    f.write_text("model: azure/gpt-4\n")
    return f


@pytest.fixture
def extra_field_yaml(tmp_path: Path) -> Path:
    """YAML with an unknown extra field (should be rejected)."""
    f = tmp_path / "extra-field.yaml"
    f.write_text("model: anthropic/claude-opus-4-6\nunknown_field: value\n")
    return f


@pytest.fixture
def empty_yaml(tmp_path: Path) -> Path:
    """Empty YAML file."""
    f = tmp_path / "empty.yaml"
    f.write_text("")
    return f
