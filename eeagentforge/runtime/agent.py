# eeagentforge/runtime/agent.py
"""AgentRuntime — the public execution interface for Phase 3.

Usage:
    from eeagentforge.config.models import AgentDefinition
    from eeagentforge.runtime.agent import AgentRuntime
    from langchain_core.messages import HumanMessage

    definition = AgentDefinition.from_yaml("agents/research.yaml")
    runtime = AgentRuntime(definition)
    answer, logs, session_id = await runtime.arun([HumanMessage(content="What is 2+2?")])

Design decisions (from CONTEXT.md):
- D-10: async-first; single public method arun() returns (str, list[StepLog], str)
- D-05/D-06: session_id param; auto-generates UUID4 if None; returned as 3rd element
- D-07: session_id passed as config["configurable"]["thread_id"] to LangGraph
- D-11: No sync run() wrapper; callers use asyncio.run() if needed
- D-15: max_steps from AgentDefinition (default 25)
- RUNTIME-04: output_schema param implemented — post-ReAct structured extraction (D-15, D-16, D-17)
"""
from __future__ import annotations

import uuid
from typing import Any

from langchain_core.messages import BaseMessage

from eeagentforge.config.models import AgentDefinition
from eeagentforge.runtime.graph import build_graph
from eeagentforge.runtime.state import StepLog


class AgentRuntime:
    """Executes a ReAct loop for one AgentDefinition.

    Thread-safety: Each arun() call is independent (no shared mutable state
    between calls). The compiled graph is shared across calls — it is stateless
    (no checkpointer in Phase 3).

    Args:
        definition: Validated AgentDefinition. Reads model, tools, max_steps, system_prompt.
        llm: Optional BaseChatModel override. Defaults to get_llm(definition).
             Inject a stub here in tests to avoid real API calls.
        registry: Optional ToolRegistry override. Defaults to the module-level singleton
                  from eeagentforge.tools (which pre-registers echo and calculator).
    """

    def __init__(
        self,
        definition: AgentDefinition,
        llm: Any = None,
        registry: Any = None,
        checkpointer: Any = None,
    ) -> None:
        self._definition = definition

        # Resolve LLM — inject in tests, or build from definition in production
        if llm is None:
            from eeagentforge.providers.registry import get_llm  # lazy import
            llm = get_llm(definition)
        self._llm = llm

        # Resolve tool registry
        if registry is None:
            from eeagentforge.tools import registry as default_registry  # lazy import
            registry = default_registry
        self._registry = registry

        # Store checkpointer for session persistence (D-05)
        self._checkpointer = checkpointer

        # Track last session_id used in astream() — readable by chat route after generator exhausts
        self._last_session_id: str = ""

        # Build whitelisted tools dict — raises ValueError here if YAML lists unknown tools
        if definition.tools:
            self._tools = self._registry.get_tools_for_agent(definition.tools)
        else:
            self._tools = {}

        # Memory client — None for 'none' and 'session_only' strategies (D-14)
        # Raises ValueError if strategy='persistent' and agent_id is empty string.
        from eeagentforge.memory.manager import get_memory  # noqa: PLC0415 — lazy import
        self._memory = get_memory(definition)

        # Compile the graph once at construction time — reused across arun() calls
        self._graph = build_graph(
            llm=self._llm,
            tools=self._tools,
            definition=definition,
            checkpointer=checkpointer,
            memory=self._memory,
        )

    async def arun(
        self,
        messages: list[BaseMessage],
        output_schema: Any = None,
        session_id: str | None = None,
    ) -> tuple[Any, list[StepLog], str]:
        """Execute the ReAct loop for the given message list.

        Args:
            messages: Initial conversation messages (typically [HumanMessage(...)]).
            output_schema: Optional Pydantic model class or JSON schema dict.
                           When set, runs a post-ReAct LLM call to produce a structured result.
                           Phase 4 implementation: calls llm.with_structured_output(schema).invoke().
            session_id: Optional session identifier for state continuity. If None,
                        a fresh UUID4 is generated automatically (D-05).

        Returns:
            Tuple of (final_answer, logs: list[StepLog], session_id: str).
            - final_answer: str when output_schema is None; schema instance when output_schema is set.
            - logs: One StepLog per reasoning step, in order.
            - session_id: The session identifier (provided or auto-generated UUID4).
        """
        # D-05: auto-generate UUID4 when session_id not provided
        if session_id is None:
            session_id = str(uuid.uuid4())

        # recursion_limit = max_steps * 3 prevents GraphRecursionError before the
        # custom max_steps check in reason_node fires. See Pitfall 1 in 03-RESEARCH.md.
        config = {
            "recursion_limit": self._definition.max_steps * 3,
            "configurable": {"thread_id": session_id},
        }

        result = await self._graph.ainvoke(
            {"messages": list(messages), "steps": 0, "logs": []},
            config=config,
        )

        logs: list[StepLog] = result.get("logs", [])
        final_answer = self._extract_final_answer(result["messages"])

        # RUNTIME-04: structured output post-processing (D-15, D-16, D-17)
        # This post-processing step runs AFTER the ReAct loop completes.
        # It does NOT affect tool calls, memory injection, or StepLog generation (D-17).
        if output_schema is not None:
            from langchain_core.messages import HumanMessage as _HM  # noqa: PLC0415
            # with_structured_output().invoke() is synchronous on BaseChatModel (Pitfall 6)
            structured = self._llm.with_structured_output(output_schema).invoke(
                [_HM(content=final_answer)]
            )
            return structured, logs, session_id  # D-18: return type changes to (Any, list[StepLog], str)

        return final_answer, logs, session_id

    async def astream(
        self,
        messages: list[BaseMessage],
        session_id: str | None = None,
    ):
        """Yield StepLog objects incrementally as each ReAct reasoning step completes.

        Uses LangGraph astream_events(version="v2") to observe node completions
        in real time. Yields StepLog objects via the on_chain_end filter for
        reason_node. The generator exhausts naturally when the graph reaches END.

        This method drives the SSE streaming chat endpoint in Phase 6.

        Args:
            messages: Initial conversation messages.
            session_id: Optional session identifier. Auto-generated UUID4 if None.

        Yields:
            StepLog — one per reasoning step, in order, as each step completes.

        Note:
            The caller (FastAPI chat route) is responsible for emitting the
            final 'done' SSE event after the generator exhausts. The generator
            does NOT yield a sentinel — it simply stops.

        Design decision (Claude's Discretion from 06-CONTEXT.md):
            Uses astream_events() approach for true streaming.
            If event name filtering yields no steps (Pitfall 1 in 06-RESEARCH.md),
            the executor should check the actual event names by temporarily printing
            all event["name"] values, then tighten the filter.
        """
        if session_id is None:
            session_id = str(uuid.uuid4())

        config = {
            "recursion_limit": self._definition.max_steps * 3,
            "configurable": {"thread_id": session_id},
        }

        # Track session_id as instance state so chat route can read it after generator exhausts.
        # This is safe because astream() is not re-entrant (one call per runtime instance at a time).
        self._last_session_id = session_id

        async for event in self._graph.astream_events(
            {"messages": list(messages), "steps": 0, "logs": []},
            config=config,
            version="v2",
        ):
            kind = event.get("event")
            # reason_node emits on_chain_end when a reasoning step completes.
            # Pitfall 1: if name is prefixed (e.g. "agent:reason_node"), adjust filter below.
            if kind == "on_chain_end" and event.get("name") == "reason_node":
                output = event.get("data", {}).get("output", {})
                logs: list = output.get("logs", [])
                if logs:
                    yield logs[-1]   # yield the most recently appended StepLog

    @staticmethod
    def _extract_final_answer(messages: list[BaseMessage]) -> str:
        """Extract the final text answer from the message list.

        The final answer is the content of the last AIMessage that has no tool_calls.
        Falls back to the last message's content if no clean final answer is found.

        Handles:
        - Empty content string for tool-call-only steps (Pitfall 3)
        - max_steps termination messages that start with '[max_steps reached]'
        """
        from langchain_core.messages import AIMessage  # local import to avoid circularity

        # Walk messages in reverse to find last AIMessage without tool_calls
        for msg in reversed(messages):
            if isinstance(msg, AIMessage) and not getattr(msg, "tool_calls", None):
                return msg.content or ""

        # Fallback: return last message content
        if messages:
            last = messages[-1]
            return getattr(last, "content", "") or ""

        return ""
