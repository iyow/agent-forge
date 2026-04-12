"""Central orchestrator for multi-agent group chat."""

from __future__ import annotations

import asyncio
import logging
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, AsyncIterator

from langchain_core.messages import AIMessage, HumanMessage

from eeagentforge.groupchat.mention import parse_mentions
from eeagentforge.groupchat.models import (
    GroupChat,
    GroupMember,
    GroupMessage,
    ReceiveStrategy,
)
from eeagentforge.groupchat.store import GroupChatStore
from eeagentforge.groupchat.strategy import build_context, should_receive
from eeagentforge.runtime.state import StepLog

logger = logging.getLogger(__name__)


class GroupChatOrchestrator:
    """Dispatches messages to agents based on group chat strategies."""

    def __init__(self, store: GroupChatStore) -> None:
        self._store = store
        self._locks: dict[str, asyncio.Lock] = {}
        self._runtimes: dict[tuple[str, str], Any] = {}

    # --- Public API ---

    async def handle_message(
        self,
        group_id: str,
        message: str,
        user_id: str,
    ) -> AsyncIterator[dict]:
        """Process a user message and yield SSE event dicts.

        Acquires per-group lock to serialize concurrent messages.
        """
        lock = self._locks.setdefault(group_id, asyncio.Lock())
        async with lock:
            async for event in self._dispatch(group_id, message, user_id):
                yield event

    def invalidate_runtime(self, group_id: str, agent_id: str) -> None:
        """Remove cached runtime for a member (called on member removal)."""
        self._runtimes.pop((group_id, agent_id), None)

    def invalidate_group(self, group_id: str) -> None:
        """Remove all cached runtimes for a group (called on group deletion)."""
        keys = [k for k in self._runtimes if k[0] == group_id]
        for k in keys:
            del self._runtimes[k]

    # --- Core Dispatch ---

    async def _dispatch(
        self,
        group_id: str,
        message: str,
        user_id: str,
    ) -> AsyncIterator[dict]:
        group = await self._store.get_group(group_id)
        if group is None:
            yield {"event": "error", "message": f"Group {group_id} not found"}
            return

        # Check max_rounds limit
        if group.current_round >= group.max_rounds:
            yield {
                "event": "error",
                "message": f"Group {group_id} reached max_rounds ({group.max_rounds})",
            }
            return

        # Parse mentions and persist user message
        mentions = parse_mentions(message)
        user_msg = GroupMessage(
            id=str(uuid.uuid4()),
            group_id=group_id,
            sender_type="user",
            sender_id=user_id,
            content=message,
            mentions=mentions,
            timestamp=datetime.now(timezone.utc),
        )
        await self._store.add_message(user_msg)
        await self._store.increment_round(group_id)

        # Refresh group to get updated round
        group = await self._store.get_group(group_id)

        # Determine which agents should respond
        targets = self._filter_targets(group.members, user_msg)

        # Dispatch based on mode
        async for event in self._dispatch_by_mode(
            group, targets, user_msg, depth=0
        ):
            yield event

        yield {
            "event": "round_done",
            "round": group.current_round,
            "total_agents_responded": len(targets),
            "group_id": group_id,
        }

    def _filter_targets(
        self,
        members: list[GroupMember],
        message: GroupMessage,
    ) -> list[GroupMember]:
        return [m for m in members if should_receive(m, message)]

    async def _dispatch_by_mode(
        self,
        group: GroupChat,
        targets: list[GroupMember],
        trigger_msg: GroupMessage,
        depth: int,
    ) -> AsyncIterator[dict]:
        if not targets:
            return

        if group.dispatch_mode == "parallel":
            async for event in self._dispatch_parallel(group, targets, depth):
                yield event
        elif group.dispatch_mode == "serial":
            async for event in self._dispatch_serial(group, targets, depth):
                yield event
        elif group.dispatch_mode == "dependency":
            async for event in self._dispatch_dependency(group, targets, depth):
                yield event

    # --- Parallel ---

    async def _dispatch_parallel(
        self,
        group: GroupChat,
        targets: list[GroupMember],
        depth: int,
    ) -> AsyncIterator[dict]:
        queue: asyncio.Queue[dict | None] = asyncio.Queue()

        async def _worker(member: GroupMember) -> None:
            try:
                async for event in self._call_agent_streaming(
                    member.agent_id, group, depth
                ):
                    await queue.put(event)
            except Exception as exc:
                logger.error("Agent %s worker failed: %s", member.agent_id, exc)
                await queue.put({
                    "event": "agent_error",
                    "agent_id": member.agent_id,
                    "error": str(exc),
                })
            await queue.put(None)  # sentinel

        tasks = [asyncio.create_task(_worker(m)) for m in targets]

        finished = 0
        while finished < len(targets):
            item = await queue.get()
            if item is None:
                finished += 1
            else:
                yield item

        # Ensure cleanup
        for t in tasks:
            if not t.done():
                t.cancel()

    # --- Serial ---

    async def _dispatch_serial(
        self,
        group: GroupChat,
        targets: list[GroupMember],
        depth: int,
    ) -> AsyncIterator[dict]:
        sorted_targets = sorted(targets, key=lambda m: m.priority)
        for member in sorted_targets:
            async for event in self._call_agent_streaming(
                member.agent_id, group, depth
            ):
                yield event

    # --- Dependency (Topological Sort) ---

    async def _dispatch_dependency(
        self,
        group: GroupChat,
        targets: list[GroupMember],
        depth: int,
    ) -> AsyncIterator[dict]:
        target_ids = {m.agent_id for m in targets}
        all_member_ids = {m.agent_id for m in group.members}

        # Build adjacency from targets only
        in_degree: dict[str, int] = {}
        dependents: dict[str, list[str]] = defaultdict(list)

        for m in targets:
            active_deps = [
                d for d in m.depends_on if d in target_ids
            ]
            # Deps filtered out by strategy are treated as satisfied
            filtered_deps = [
                d for d in m.depends_on
                if d in all_member_ids and d not in target_ids
            ]
            if filtered_deps:
                logger.warning(
                    "Agent(s) %s filtered by strategy, treating as satisfied "
                    "for dependent %s",
                    filtered_deps,
                    m.agent_id,
                )
            in_degree[m.agent_id] = len(active_deps)
            for dep in active_deps:
                dependents[dep].append(m.agent_id)

        ready = [aid for aid, deg in in_degree.items() if deg == 0]

        while ready:
            agent_id = ready.pop(0)
            async for event in self._call_agent_streaming(
                agent_id, group, depth
            ):
                yield event

            for dep_id in dependents.get(agent_id, []):
                in_degree[dep_id] -= 1
                if in_degree[dep_id] == 0:
                    ready.append(dep_id)

    # --- Streaming Agent Invocation ---

    async def _call_agent_streaming(
        self,
        agent_id: str,
        group: GroupChat,
        depth: int,
    ) -> AsyncIterator[dict]:
        """Stream SSE events as agent processes: start -> steps -> done/error.

        Emits agent_start immediately so the frontend shows a thinking indicator
        before any LLM work begins.
        """
        yield {
            "event": "agent_start",
            "agent_id": agent_id,
            "round": group.current_round,
        }

        try:
            runtime = await self._get_or_create_runtime(group.group_id, agent_id)
            member = next(m for m in group.members if m.agent_id == agent_id)

            # Build visible context from message history
            all_messages = await self._store.get_messages(group.group_id)
            visible = build_context(member, all_messages)

            # Convert GroupMessages to LangChain messages
            lc_messages = self._to_langchain_messages(visible, group, agent_id)

            # Use round-scoped thread_id for checkpoint isolation
            session_id = f"{group.group_id}:{agent_id}:{group.current_round}"

            accumulated_logs: list[StepLog] = []
            async for step_log in runtime.astream(lc_messages, session_id=session_id):
                accumulated_logs.append(step_log)
                if step_log.tool_name is not None:
                    yield {
                        "event": "agent_step",
                        "agent_id": agent_id,
                        "round": group.current_round,
                        "tool_name": step_log.tool_name,
                        "tool_input": step_log.tool_input,
                    }

            answer = next(
                (
                    s.reasoning
                    for s in reversed(accumulated_logs)
                    if s.tool_name is None
                ),
                accumulated_logs[-1].reasoning if accumulated_logs else "",
            )

            yield {
                "event": "agent_done",
                "agent_id": agent_id,
                "round": group.current_round,
                "answer": answer,
            }

            # Persist agent reply
            reply_mentions = parse_mentions(answer)
            reply_msg = GroupMessage(
                id=str(uuid.uuid4()),
                group_id=group.group_id,
                sender_type="agent",
                sender_id=agent_id,
                content=answer,
                mentions=reply_mentions,
                timestamp=datetime.now(timezone.utc),
            )
            await self._store.add_message(reply_msg)

            # Chain: if agent @mentioned others and within depth limit.
            # Filter out self-mentions and "all" to prevent echo loops
            # (e.g., echo-agent reflects @mentions → infinite chain).
            if reply_mentions and depth + 1 < group.max_agent_depth:
                filtered_mentions = {
                    m for m in reply_mentions if m != agent_id and m != "all"
                }
                chain_targets = [
                    m
                    for m in group.members
                    if m.agent_id in filtered_mentions
                ]
                if chain_targets:
                    async for event in self._dispatch_by_mode(
                        group, chain_targets, reply_msg, depth + 1
                    ):
                        yield event

        except Exception as exc:
            logger.error("Agent %s failed: %s", agent_id, exc)
            yield {
                "event": "agent_error",
                "agent_id": agent_id,
                "error": str(exc),
            }

    async def _get_or_create_runtime(self, group_id: str, agent_id: str) -> Any:
        key = (group_id, agent_id)
        if key not in self._runtimes:
            from eeagentforge.factory import registry
            from eeagentforge.factory.factory import AgentFactory
            from eeagentforge.factory.checkpointer import get_checkpointer

            definition = registry.get(agent_id)
            # Cap max_steps for group chat to prevent runaway tool loops.
            # Agents in group conversations should respond concisely.
            group_max_steps = min(definition.max_steps, 5)
            group_definition = definition.model_copy(
                update={"max_steps": group_max_steps}
            )
            checkpointer = await get_checkpointer()
            self._runtimes[key] = AgentFactory.build_from_definition(
                group_definition, checkpointer=checkpointer
            )
        return self._runtimes[key]

    def _to_langchain_messages(
        self,
        messages: list[GroupMessage],
        group: GroupChat,
        agent_id: str,
    ) -> list:
        """Convert GroupMessages to LangChain BaseMessage list.

        Key design:
        1. Group context is prepended to the first user message (not a separate
           message) to avoid consecutive HumanMessages at the start.
        2. Consecutive HumanMessages are merged — Bedrock and other strict APIs
           require strict user/assistant role alternation.
        3. A trailing HumanMessage is appended when the list ends with AIMessage,
           since some models reject assistant-final message lists.
        """
        member_names = [m.agent_id for m in group.members]
        context_prefix = (
            f"[Group Chat: '{group.name}'] You are '{agent_id}'. "
            f"Other members: {', '.join(n for n in member_names if n != agent_id)}. "
            f"@mention agents to ask for help. "
            f"IMPORTANT: This is a group conversation. "
            f"Give a direct, concise answer. "
            f"Do NOT use tools unless the user explicitly asks for computation or lookup. "
            f"Do NOT repeat or echo the user's message.\n\n"
        )

        # --- Step 1: build raw message list ---
        raw: list = []
        for msg in messages:
            if msg.sender_type == "user":
                raw.append(HumanMessage(content=msg.content))
            elif msg.sender_id == agent_id:
                raw.append(AIMessage(content=msg.content))
            else:
                raw.append(
                    HumanMessage(content=f"[{msg.sender_id}]: {msg.content}")
                )

        # Prepend group context into the first HumanMessage
        if raw and isinstance(raw[0], HumanMessage):
            raw[0] = HumanMessage(content=context_prefix + raw[0].content)
        else:
            raw.insert(0, HumanMessage(content=context_prefix.rstrip()))

        # --- Step 2: merge consecutive HumanMessages (Bedrock alternation) ---
        merged: list = []
        for msg in raw:
            if (
                merged
                and isinstance(msg, HumanMessage)
                and isinstance(merged[-1], HumanMessage)
            ):
                merged[-1] = HumanMessage(
                    content=merged[-1].content + "\n\n" + msg.content
                )
            else:
                merged.append(msg)

        # --- Step 3: ensure ends with HumanMessage for Bedrock ---
        if merged and isinstance(merged[-1], AIMessage):
            merged.append(
                HumanMessage(
                    content="Please respond to the latest group chat message."
                )
            )

        return merged

