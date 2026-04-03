# tests/runtime/test_agent.py
"""End-to-end tests for AgentRuntime.arun() — covers RUNTIME-01, RUNTIME-02, RUNTIME-03."""
import pytest
from unittest.mock import AsyncMock, patch
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from eeagentforge.runtime.agent import AgentRuntime
from eeagentforge.runtime.state import StepLog
from tests.runtime.conftest import make_definition


async def test_arun_returns_string_and_step_logs(stub_llm):
    """arun() must return (str, list[StepLog], str) — D-10, D-14, D-06."""
    definition = make_definition()
    # stub_llm.ainvoke already returns AIMessage(content="Final answer: stub")
    runtime = AgentRuntime(definition=definition, llm=stub_llm)
    answer, logs, session_id = await runtime.arun([HumanMessage(content="What is 2+2?")])
    assert isinstance(answer, str)
    assert len(answer) > 0
    assert isinstance(logs, list)
    assert len(logs) >= 1
    assert all(isinstance(log, StepLog) for log in logs)
    assert isinstance(session_id, str)
    assert len(session_id) > 0


async def test_arun_max_steps_terminates_cleanly(stub_llm):
    """arun() must stop at max_steps and return partial result — RUNTIME-02."""
    # Make the stub always return a tool call (would loop forever without max_steps)
    stub_llm.ainvoke.return_value = AIMessage(
        content="",
        tool_calls=[{"id": "c1", "name": "echo", "args": {"text": "hi"}}],
    )
    definition = make_definition(max_steps=2, tools=["echo"])

    from langchain_core.tools import tool as lc_tool
    @lc_tool
    async def echo(text: str) -> str:
        """Echo."""
        return text

    from eeagentforge.tools.registry import ToolRegistry
    reg = ToolRegistry()
    reg._tools["echo"] = echo

    runtime = AgentRuntime(definition=definition, llm=stub_llm, registry=reg)
    answer, logs, session_id = await runtime.arun([HumanMessage(content="loop forever")])
    assert "[max_steps reached]" in answer
    assert len(logs) <= definition.max_steps + 1
    assert isinstance(session_id, str)
    assert len(session_id) > 0


async def test_arun_tool_error_does_not_crash(stub_llm):
    """arun() must not raise when a tool throws an exception — RUNTIME-03."""
    # First call: tool call; second call: final answer
    stub_llm.ainvoke.side_effect = [
        AIMessage(content="", tool_calls=[{"id": "c2", "name": "broken", "args": {"x": "y"}}]),
        AIMessage(content="I handled the error.", tool_calls=[]),
    ]
    definition = make_definition(max_steps=5, tools=["broken"])

    from langchain_core.tools import tool as lc_tool
    @lc_tool
    async def broken(x: str) -> str:
        """Always fails."""
        raise ValueError("tool exploded")

    from eeagentforge.tools.registry import ToolRegistry
    reg = ToolRegistry()
    reg._tools["broken"] = broken

    runtime = AgentRuntime(definition=definition, llm=stub_llm, registry=reg)
    answer, logs, session_id = await runtime.arun([HumanMessage(content="do it")])
    # Must not raise; answer is the final LLM response after observing the error
    assert isinstance(answer, str)
    assert isinstance(session_id, str)
    assert len(session_id) > 0


async def test_arun_accepts_output_schema_param(stub_llm):
    """arun() must accept optional output_schema without error — RUNTIME-04 stub."""
    definition = make_definition()
    runtime = AgentRuntime(definition=definition, llm=stub_llm)
    answer, logs, session_id = await runtime.arun(
        [HumanMessage(content="hello")],
        output_schema=None,
    )
    assert isinstance(answer, str)
    assert isinstance(session_id, str)
    assert len(session_id) > 0


async def test_arun_auto_generates_session_id(stub_llm):
    """arun() must auto-generate a UUID session_id when none is provided — D-05."""
    definition = make_definition()
    runtime = AgentRuntime(definition=definition, llm=stub_llm)
    _, _, sid1 = await runtime.arun([HumanMessage(content="first")])
    _, _, sid2 = await runtime.arun([HumanMessage(content="second")])
    assert isinstance(sid1, str) and len(sid1) > 0
    assert isinstance(sid2, str) and len(sid2) > 0
    assert sid1 != sid2  # each call without session_id gets a fresh UUID


async def test_arun_accepts_session_id_param(stub_llm):
    """arun() must accept and echo back the provided session_id — D-05/D-07."""
    definition = make_definition()
    runtime = AgentRuntime(definition=definition, llm=stub_llm)
    _, _, sid = await runtime.arun(
        [HumanMessage(content="hello")],
        session_id="test-session-001",
    )
    assert sid == "test-session-001"
