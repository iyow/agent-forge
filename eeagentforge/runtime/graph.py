# eeagentforge/runtime/graph.py
"""StateGraph construction for the ReAct loop.

build_graph() assembles the LangGraph StateGraph from nodes produced by
build_nodes(). Returns a compiled graph ready for ainvoke().

Design (from 03-RESEARCH.md Pattern 2):
  START -> reason_node -> (conditional) -> tool_node -> reason_node (loop)
                                       -> END (when no tool_calls)
"""
from __future__ import annotations

from typing import Any, Optional

from langchain_core.tools import BaseTool
from langgraph.graph import END, START, StateGraph

from eeagentforge.config.models import AgentDefinition
from eeagentforge.runtime.nodes import build_nodes
from eeagentforge.runtime.state import AgentState


def build_graph(
    llm: Any,
    tools: dict[str, BaseTool],
    definition: AgentDefinition,
    checkpointer: Any = None,
    memory: Optional[Any] = None,
):
    """Build and compile the ReAct StateGraph.

    Args:
        llm: BaseChatModel (or stub for tests). bind_tools() is called inside build_nodes().
        tools: Dict of {name: BaseTool} for this agent's whitelisted tools.
        definition: Validated AgentDefinition — max_steps and system_prompt are read here.
        checkpointer: Optional LangGraph checkpointer (e.g. AsyncSqliteSaver).
                      Defaults to None — stateless single-call execution.

    Returns:
        CompiledStateGraph ready for .ainvoke() / .astream_events().
        # checkpointer=None -> stateless (Phase 3 behavior preserved)
        # checkpointer=AsyncSqliteSaver -> session state persisted (Phase 5)
    """
    reason_node, tool_node = build_nodes(llm=llm, tools=tools, definition=definition, memory=memory)

    def should_continue(state: AgentState) -> str:
        """Route to tool_node if the last AIMessage has tool calls; otherwise END."""
        if not state["messages"]:
            return END
        last_msg = state["messages"][-1]
        # AIMessage with tool_calls -> dispatch to tool_node
        if getattr(last_msg, "tool_calls", None):
            return "tool_node"
        return END

    graph = StateGraph(AgentState)
    graph.add_node("reason_node", reason_node)
    graph.add_node("tool_node", tool_node)
    graph.add_edge(START, "reason_node")
    graph.add_conditional_edges("reason_node", should_continue)
    graph.add_edge("tool_node", "reason_node")

    return graph.compile(checkpointer=checkpointer)
