# eeagentforge/runtime/state.py
"""AgentState TypedDict and StepLog dataclass — Phase 3 state contracts.

These are the core state contracts for the Phase 3 runtime.
- AgentState: shared mutable state passed between LangGraph nodes (3 fields, hard cap from PITFALLS.md is 12)
- StepLog: immutable record of one ReAct step (8 fields per D-13)

Import paths for downstream consumers:
  from eeagentforge.runtime.state import AgentState, StepLog
"""
from __future__ import annotations

import dataclasses
from datetime import datetime, timezone
from typing import Annotated, Optional, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


# ---------------------------------------------------------------------------
# StepLog — immutable record of a single ReAct step (D-13)
# ---------------------------------------------------------------------------

@dataclasses.dataclass
class StepLog:
    """One-step execution record produced by reason_node or tool_node.

    Callers receive list[StepLog] from AgentRuntime.arun().
    Phase 6 (FastAPI) streams these logs as SSE events.

    Fields are ordered: required first, optional with defaults last.
    8 fields per D-13 spec.
    """

    step: int
    """1-indexed step number within the current arun() call."""

    reasoning: str
    """LLM output text for this step. Empty string (not None) for tool-call-only steps."""

    tool_name: Optional[str] = None
    """Name of the tool called in this step. None if this is a final-answer step."""

    tool_input: Optional[dict] = None
    """Parsed arguments passed to the tool. None if no tool call."""

    observation: Optional[str] = None
    """Tool result (or error string) observed in this step. None for final-answer steps."""

    timestamp: datetime = dataclasses.field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    """UTC timestamp when this step completed."""

    token_count: Optional[int] = None
    """Total tokens consumed in this step from LLM usage_metadata. None if provider omits metadata."""

    duration_ms: float = 0.0
    """Wall-clock duration of this step in milliseconds."""


# ---------------------------------------------------------------------------
# AgentState — shared mutable state for LangGraph nodes
# ---------------------------------------------------------------------------

class AgentState(TypedDict):
    """LangGraph node state — 3 fields, hard cap 12 (PITFALLS.md).

    Used as the schema argument to StateGraph(AgentState).

    Fields:
        messages: Conversation history with add_messages reducer (appends, deduplicates).
        steps: Current step count. Incremented by reason_node. Checked against max_steps.
        logs: Accumulated StepLog entries for the current arun() call.

    Design constraints:
        - max_steps is NOT a state field — it is a compile-time constant captured as a
          closure in build_graph(). Constants must not live in state (PITFALLS.md).
        - Field count must remain <= 12 (AgentState god-object hard cap from PITFALLS.md).
          Current: 3 fields. Do not add fields without explicit Phase 4+ contract.
    """
    messages: Annotated[list[BaseMessage], add_messages]
    steps: int
    logs: list  # list[StepLog] — typed as list to avoid circular import issues
