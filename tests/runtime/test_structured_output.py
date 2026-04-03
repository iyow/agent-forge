# tests/runtime/test_structured_output.py
"""Tests for RUNTIME-04: structured output post-processing in arun().

CURRENT STATE: Tests against the Phase 3 stub arun() which ignores output_schema.
After Plan 04-04 implements the post-processing call, test_structured_output_returns_pydantic_model
will pass. The two tests that verify Phase 3 behavior (string return, logs) should pass now.

Design (D-15 to D-18 in 04-CONTEXT.md):
- D-16: after _extract_final_answer(), call llm.with_structured_output(schema).invoke(final_answer)
- D-17: structured extraction does NOT affect tool calls, memory, or StepLogs
- D-18: return type is (structured_result, logs) when output_schema is set
"""
import pytest
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch
from pydantic import BaseModel
from langchain_core.messages import AIMessage, HumanMessage

from eeagentforge.runtime.agent import AgentRuntime
from eeagentforge.runtime.state import StepLog

from .conftest import make_definition


class TaskResult(BaseModel):
    """Schema for structured output tests."""
    summary: str
    confidence: float


async def test_no_output_schema_returns_string(stub_llm: AsyncMock) -> None:
    """Without output_schema, arun() returns (str, list[StepLog], str) — unchanged from Phase 3."""
    definition = make_definition()
    runtime = AgentRuntime(definition, llm=stub_llm)
    result, logs, session_id = await runtime.arun([HumanMessage(content="Hello")])

    assert isinstance(result, str), f"Expected str, got {type(result)}"
    assert isinstance(logs, list)


async def test_structured_output_returns_pydantic_model(stub_llm: AsyncMock) -> None:
    """RUNTIME-04 (D-16, D-18): when output_schema is set, arun() returns an instance of the schema.

    RED STATE until Plan 04-04: arun() currently ignores output_schema and returns str.
    This test will FAIL until the post-processing call is implemented.
    """
    definition = make_definition()
    runtime = AgentRuntime(definition, llm=stub_llm)

    # Patch the runtime's LLM to also handle with_structured_output
    structured_llm_mock = MagicMock()
    structured_llm_mock.invoke.return_value = TaskResult(
        summary="Final answer: stub", confidence=0.95
    )
    stub_llm.with_structured_output = MagicMock(return_value=structured_llm_mock)

    result, logs, session_id = await runtime.arun(
        [HumanMessage(content="Summarize this for me.")],
        output_schema=TaskResult,
    )

    # D-18: result should be a TaskResult instance, not a str
    assert isinstance(result, TaskResult), (
        f"Expected TaskResult, got {type(result).__name__}. "
        "Has output_schema post-processing been implemented in agent.py?"
    )
    assert result.summary == "Final answer: stub"
    assert result.confidence == 0.95


async def test_structured_output_does_not_affect_logs(stub_llm: AsyncMock) -> None:
    """RUNTIME-04 (D-17): structured extraction does not affect StepLog generation."""
    definition = make_definition()
    runtime = AgentRuntime(definition, llm=stub_llm)

    structured_llm_mock = MagicMock()
    structured_llm_mock.invoke.return_value = TaskResult(summary="ok", confidence=1.0)
    stub_llm.with_structured_output = MagicMock(return_value=structured_llm_mock)

    _, logs, _ = await runtime.arun(
        [HumanMessage(content="Do something.")],
        output_schema=TaskResult,
    )

    # Logs must exist and all must be StepLog instances
    assert len(logs) >= 1
    for log in logs:
        assert isinstance(log, StepLog), f"Expected StepLog, got {type(log)}"


async def test_structured_output_calls_with_structured_output(stub_llm: AsyncMock) -> None:
    """RUNTIME-04 (D-16): arun() calls llm.with_structured_output(schema) then .invoke(final_answer).

    RED STATE until Plan 04-04.
    """
    definition = make_definition()
    runtime = AgentRuntime(definition, llm=stub_llm)

    structured_llm_mock = MagicMock()
    structured_llm_mock.invoke.return_value = TaskResult(summary="result", confidence=0.7)
    stub_llm.with_structured_output = MagicMock(return_value=structured_llm_mock)

    await runtime.arun(
        [HumanMessage(content="Analyze this.")],
        output_schema=TaskResult,
    )

    # Verify with_structured_output was called with the schema class
    stub_llm.with_structured_output.assert_called_once_with(TaskResult)
    # Verify .invoke() was called on the structured LLM
    structured_llm_mock.invoke.assert_called_once()
