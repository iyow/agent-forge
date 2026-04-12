# eeagentforge/runtime/nodes.py
"""Node factory for the ReAct StateGraph.

build_nodes() returns two async callables (reason_node, tool_node) that are
wired into the StateGraph in graph.py. Both functions are closures over
llm_with_tools, tools, max_steps, and system_prompt — no mutable shared state.

Design decisions (from CONTEXT.md):
- D-02: reason_node contains LLM call, max_steps check, step counter, StepLog construction
- D-03: tool_node contains tool dispatch, exception catching, error-as-observation
- D-09: tool errors are returned as 'error: ...' observation strings, not raised
- D-16/17: max_steps enforced in reason_node; partial result message format '[max_steps reached]'
"""
from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from typing import Any, Optional

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import BaseTool

from eeagentforge.config.models import AgentDefinition
from eeagentforge.runtime.state import AgentState, StepLog

logger = logging.getLogger(__name__)


def build_nodes(
    llm: Any,
    tools: dict[str, BaseTool],
    definition: AgentDefinition,
    memory: Optional[Any] = None,
) -> tuple[Any, Any]:
    """Build reason_node and tool_node as closures over llm, tools, and definition.

    Args:
        llm: A BaseChatModel (or stub). bind_tools() is called here once.
        tools: Dict of {name: BaseTool} for this agent's whitelist.
        definition: Validated AgentDefinition — reads system_prompt and max_steps.
        memory: Optional AsyncMemory instance (mem0). None for none/session_only strategy.

    Returns:
        Tuple (reason_node, tool_node) — both are async callables with signature
        (state: AgentState) -> dict suitable for LangGraph node functions.
    """
    max_steps: int = definition.max_steps
    system_prompt: str = definition.system_prompt

    # Bind tools once at construction time so the LLM knows their schemas.
    # If tools is empty, bind_tools([]) is a no-op — LLM receives no tool schemas.
    llm_with_tools = llm.bind_tools(list(tools.values()))

    # Capture agent_id for mem0 isolation (D-06) — closure variable
    agent_id: str = definition.agent_id

    # Lazy import TOP_K only when memory module is active (avoids import cost for none/session_only)
    if memory is not None:
        from eeagentforge.memory.manager import TOP_K  # noqa: PLC0415

    async def reason_node(state: AgentState) -> dict:
        """LLM reasoning step: call LLM, check max_steps, build StepLog.

        Returns a partial dict merged into AgentState by LangGraph's reducer.
        """
        t_start = time.perf_counter()
        current_step = state["steps"] + 1

        # --- max_steps enforcement (D-16, D-17) ---
        if state["steps"] >= max_steps:
            # Do NOT call the LLM — return forced-termination message immediately.
            last_content = ""
            if state["messages"]:
                last_msg = state["messages"][-1]
                last_content = getattr(last_msg, "content", "") or ""
            partial_msg = f"[max_steps reached] Partial result: {last_content}"
            termination_log = StepLog(
                step=current_step,
                reasoning=partial_msg,
                duration_ms=(time.perf_counter() - t_start) * 1000,
            )
            return {
                "messages": [AIMessage(content=partial_msg)],
                "steps": state["steps"],  # do not increment — already at limit
                "logs": state["logs"] + [termination_log],
            }

        # --- Normal reasoning path ---

        # --- Memory injection (D-05, D-10, D-11, D-12, D-14) ---
        memory_messages: list = []
        user_content: str = ""
        if memory is not None:
            for msg in state["messages"]:
                if isinstance(msg, HumanMessage):
                    user_content = getattr(msg, "content", "") or ""
                    break
            if user_content:
                try:
                    search_result = await memory.search(
                        query=user_content,
                        agent_id=agent_id,
                        limit=TOP_K,
                    )
                    retrieved: list = search_result.get("results", [])
                    if retrieved:
                        mem_text = "Relevant memories:\n" + "\n".join(
                            f"- {m['memory']}" for m in retrieved
                        )
                        memory_messages = [SystemMessage(content=mem_text)]
                except Exception as exc:  # noqa: BLE001
                    # Never crash the agent on mem0 failures
                    logger.warning("mem0 search failed, proceeding without memories: %s", exc)

        # D-10: memory injected between system_prompt and conversation messages
        all_messages = (
            [SystemMessage(content=system_prompt)]
            + memory_messages
            + list(state["messages"])
        )

        # Consolidate consecutive SystemMessages at the start into a single one
        # to avoid "Received multiple non-consecutive system messages" API warnings.
        # This handles: agent system_prompt + memory SystemMessage + group-chat context SystemMessage.
        system_parts: list[str] = []
        non_system_messages: list = []
        past_system = False
        for msg in all_messages:
            if not past_system and isinstance(msg, SystemMessage):
                system_parts.append(msg.content)
            else:
                past_system = True
                non_system_messages.append(msg)
        final_messages = (
            [SystemMessage(content="\n\n".join(system_parts))] + non_system_messages
            if system_parts
            else non_system_messages
        )

        response: AIMessage = await llm_with_tools.ainvoke(final_messages)

        # Extract token count — usage_metadata is a TypedDict (dict), use .get() (Pitfall 4)
        token_count: int | None = None
        if response.usage_metadata:
            token_count = response.usage_metadata.get("total_tokens")

        # Extract tool call info for StepLog (first tool call only — multi-tool captured by tool_node)
        tool_name: str | None = None
        tool_input: dict | None = None
        if response.tool_calls:
            tool_name = response.tool_calls[0].get("name")
            tool_input = response.tool_calls[0].get("args")

        # Normalize content: Claude 4.x returns content as list[dict] content blocks
        # e.g. [{"type": "text", "text": "...", "index": 0}] — extract text only.
        raw_content = response.content
        if isinstance(raw_content, list):
            normalized_content = " ".join(
                block.get("text", "")
                for block in raw_content
                if isinstance(block, dict) and block.get("type") == "text"
            )
        else:
            normalized_content = raw_content or ""

        # Create a fresh AIMessage copy to prevent LangGraph add_messages ID-mutation
        # from causing the same object returned by a stub to be treated as a duplicate.
        # In production, each LLM call returns a new object, but tests reuse the same
        # AIMessage instance via AsyncMock.return_value — copying ensures unique IDs.
        fresh_response = AIMessage(
            content=normalized_content,
            tool_calls=list(response.tool_calls) if response.tool_calls else [],
        )

        step_log = StepLog(
            step=current_step,
            reasoning=fresh_response.content,  # already normalized to "" above
            tool_name=tool_name,
            tool_input=tool_input,
            timestamp=datetime.now(timezone.utc),
            token_count=token_count,
            duration_ms=(time.perf_counter() - t_start) * 1000,
        )

        # --- Store turn in memory (D-05 step 3) ---
        if memory is not None and user_content:
            turn_messages = [
                {"role": "user", "content": user_content},
                {"role": "assistant", "content": fresh_response.content or ""},
            ]
            try:
                await memory.add(
                    messages=turn_messages,
                    agent_id=agent_id,
                )
            except Exception as exc:  # noqa: BLE001
                logger.warning("mem0 add failed, memory not stored: %s", exc)

        return {
            "messages": [fresh_response],
            "steps": state["steps"] + 1,
            "logs": state["logs"] + [step_log],
        }

    async def tool_node(state: AgentState) -> dict:
        """Tool dispatch step: execute each tool call, catch errors, produce ToolMessages.

        Each tool call in the last AIMessage is dispatched and wrapped in a ToolMessage.
        Exceptions are caught and returned as 'error: ...' observation strings (D-09).
        ToolMessage.tool_call_id must match AIMessage.tool_calls[i]["id"] (Pitfall 2).
        """
        last_msg = state["messages"][-1]
        tool_messages: list[ToolMessage] = []

        for i, tool_call in enumerate(last_msg.tool_calls):
            name: str = tool_call["name"]
            args: dict = tool_call["args"]
            call_id: str = tool_call["id"]

            try:
                t = tools[name]
                observation: str = str(await t.ainvoke(args))
            except Exception as exc:
                observation = f"error: {exc}"  # D-09: error as observation, not propagated

            tool_messages.append(
                ToolMessage(content=observation, tool_call_id=call_id)
            )

        return {
            "messages": tool_messages,
        }

    return reason_node, tool_node
