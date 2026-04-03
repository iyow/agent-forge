# tests/factory/test_registry.py
"""Tests for AgentRegistry — covers D-08 interface specification."""
import pytest
from eeagentforge.factory.agent_registry import AgentRegistry
from eeagentforge.config.models import AgentDefinition


@pytest.fixture
def fresh_registry():
    """Fresh AgentRegistry instance per test — avoids singleton state bleed (D-08 Pitfall 4)."""
    return AgentRegistry()


def test_register_and_get(fresh_registry):
    """register() stores AgentDefinition; get() retrieves by agent_id."""
    defn = fresh_registry.register("agents/echo_agent.yaml")
    assert isinstance(defn, AgentDefinition)
    retrieved = fresh_registry.get("echo-agent")
    assert retrieved.agent_id == "echo-agent"


def test_register_returns_definition(fresh_registry):
    """register() return value is AgentDefinition with agent_id set."""
    defn = fresh_registry.register("agents/echo_agent.yaml")
    assert isinstance(defn, AgentDefinition)
    assert defn.agent_id == "echo-agent"


def test_list_all_returns_all_registered(fresh_registry):
    """list_all() returns all registered AgentDefinitions."""
    fresh_registry.register("agents/echo_agent.yaml")
    fresh_registry.register("agents/calculator_agent.yaml")
    all_agents = fresh_registry.list_all()
    assert len(all_agents) == 2
    agent_ids = [a.agent_id for a in all_agents]
    assert "echo-agent" in agent_ids
    assert "calculator-agent" in agent_ids


def test_unregister_removes_agent(fresh_registry):
    """unregister() removes the agent; subsequent get() raises KeyError."""
    fresh_registry.register("agents/echo_agent.yaml")
    fresh_registry.unregister("echo-agent")
    with pytest.raises(KeyError):
        fresh_registry.get("echo-agent")


def test_get_unknown_raises_key_error(fresh_registry):
    """get() on unregistered agent_id raises KeyError."""
    with pytest.raises(KeyError):
        fresh_registry.get("no-such-agent-xyz")


def test_scan_dir_registers_all_yaml(fresh_registry):
    """scan_dir() registers all .yaml files in the directory."""
    registered = fresh_registry.scan_dir("agents/")
    assert len(registered) >= 2
    all_ids = [a.agent_id for a in fresh_registry.list_all()]
    assert "echo-agent" in all_ids
    assert "calculator-agent" in all_ids
