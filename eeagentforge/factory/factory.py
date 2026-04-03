# eeagentforge/factory/factory.py
"""AgentFactory — single entry point for creating AgentRuntime instances.

Design decisions (from 05-CONTEXT.md):
- D-01: AgentFactory.build(yaml_path: str) -> AgentRuntime — static method, full path.
- D-02: Every build() call creates a new AgentRuntime. No caching. Caller owns lifecycle.
- D-03: YAML load failure raises ValueError or FileNotFoundError, never returns None.
- D-04: Static method — no instantiation needed: runtime = AgentFactory.build("agents/echo.yaml").

Additional params (Claude's discretion per CONTEXT.md):
- llm: Optional test injection to avoid real API calls.
- checkpointer: Optional test injection (MemorySaver) or production singleton (AsyncSqliteSaver).
  When None in production, caller should pass await get_checkpointer() from checkpointer.py.
"""
from __future__ import annotations


class AgentFactory:
    """Factory for creating AgentRuntime instances from YAML config files.

    All methods are static — no instantiation needed.

    Usage:
        from eeagentforge.factory import AgentFactory

        # Production:
        runtime = AgentFactory.build("agents/research.yaml")

        # Tests (inject stubs to avoid real API calls):
        from langgraph.checkpoint.memory import MemorySaver
        runtime = AgentFactory.build("agents/echo.yaml", llm=stub_llm, checkpointer=MemorySaver())
    """

    @staticmethod
    def build(
        yaml_path: str,
        llm=None,
        checkpointer=None,
    ):
        """Load YAML config and create a ready-to-run AgentRuntime.

        Args:
            yaml_path: Path to the agent YAML config file.
            llm: Optional BaseChatModel override. Injects a stub in tests; defaults to
                 get_llm(definition) in production via lazy import inside AgentRuntime.
            checkpointer: Optional LangGraph checkpointer. Pass MemorySaver() in tests;
                          pass await get_checkpointer() in production async context.
                          When None, AgentRuntime operates without session persistence.

        Returns:
            AgentRuntime instance, ready to call .arun() on.

        Raises:
            FileNotFoundError: If yaml_path does not exist.
            ValueError: If YAML schema is invalid (human-readable message from Pydantic).
        """
        from eeagentforge.config.models import AgentDefinition  # lazy import
        from eeagentforge.runtime.agent import AgentRuntime  # lazy import

        # D-03: ValueError or FileNotFoundError from from_yaml() propagates naturally.
        # Never return None — if YAML is bad, raise immediately.
        definition = AgentDefinition.from_yaml(yaml_path)

        return AgentRuntime(
            definition=definition,
            llm=llm,
            checkpointer=checkpointer,
        )

    @staticmethod
    def build_from_definition(
        definition,
        llm=None,
        checkpointer=None,
    ):
        """Create an AgentRuntime from an already-loaded AgentDefinition.

        Used by Phase 6 chat route which holds a definition from the registry —
        AgentFactory.build() takes a file path and would re-read the YAML.
        This method skips the YAML load step (Pitfall 4 in 06-RESEARCH.md).

        Args:
            definition: AgentDefinition instance (already validated).
            llm: Optional BaseChatModel override for testing.
            checkpointer: Optional LangGraph checkpointer.

        Returns:
            AgentRuntime instance, ready to call .arun() or .astream() on.
        """
        from eeagentforge.runtime.agent import AgentRuntime  # lazy import

        return AgentRuntime(
            definition=definition,
            llm=llm,
            checkpointer=checkpointer,
        )
