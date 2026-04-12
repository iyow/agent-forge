# tests/groupchat/test_orchestrator.py
import pytest
import asyncio
from datetime import datetime, timezone
from unittest.mock import MagicMock

from eeagentforge.groupchat.models import (
    GroupChat,
    GroupMember,
    GroupMessage,
    ReceiveStrategy,
    VisibilityStrategy,
)
from eeagentforge.groupchat.orchestrator import GroupChatOrchestrator
from eeagentforge.groupchat.store import GroupChatStore
from eeagentforge.runtime.state import StepLog


def _make_step_log(reasoning: str, tool_name: str | None = None) -> StepLog:
    return StepLog(
        step=1,
        reasoning=reasoning,
        tool_name=tool_name,
        tool_input=None,
        observation=None,
        timestamp=datetime.now(timezone.utc),
        duration_ms=10.0,
    )


def _make_fake_runtime(answer: str):
    """Create a mock runtime whose astream yields a single final-answer StepLog."""
    runtime = MagicMock()

    async def _astream(messages, session_id=None):
        yield _make_step_log(answer, tool_name=None)

    runtime.astream = _astream
    return runtime


def _inject_runtime(orchestrator, group_id: str, agent_id: str, runtime):
    """Pre-populate the orchestrator's runtime cache to avoid real factory."""
    orchestrator._runtimes[(group_id, agent_id)] = runtime


@pytest.fixture
async def store(tmp_path):
    s = GroupChatStore(str(tmp_path / "orch_test.db"))
    await s.initialize()
    yield s
    await s.close()


@pytest.fixture
def orchestrator(store):
    return GroupChatOrchestrator(store)


class TestParallelDispatch:
    async def test_all_agents_respond(self, orchestrator, store):
        gc = GroupChat(
            group_id="grp-par",
            name="Parallel",
            members=[
                GroupMember(agent_id="a", receive_strategy=ReceiveStrategy.ALL),
                GroupMember(agent_id="b", receive_strategy=ReceiveStrategy.ALL),
            ],
            dispatch_mode="parallel",
            created_at=datetime.now(timezone.utc),
        )
        await store.create_group(gc)

        _inject_runtime(orchestrator, "grp-par", "a", _make_fake_runtime("Reply from a"))
        _inject_runtime(orchestrator, "grp-par", "b", _make_fake_runtime("Reply from b"))

        events = []
        async for event in orchestrator.handle_message("grp-par", "hello", "user-1"):
            events.append(event)

        start_events = [e for e in events if e.get("event") == "agent_start"]
        done_events = [e for e in events if e.get("event") == "agent_done"]
        assert len(start_events) == 2
        assert len(done_events) == 2

    async def test_agent_start_before_done(self, orchestrator, store):
        """Verify agent_start is emitted before agent_done for each agent."""
        gc = GroupChat(
            group_id="grp-order",
            name="Order",
            members=[GroupMember(agent_id="a", receive_strategy=ReceiveStrategy.ALL)],
            dispatch_mode="parallel",
            created_at=datetime.now(timezone.utc),
        )
        await store.create_group(gc)

        _inject_runtime(orchestrator, "grp-order", "a", _make_fake_runtime("Reply"))

        events = []
        async for event in orchestrator.handle_message("grp-order", "hi", "user-1"):
            events.append(event)

        a_events = [e for e in events if e.get("agent_id") == "a"]
        event_types = [e["event"] for e in a_events]
        assert event_types.index("agent_start") < event_types.index("agent_done")

    async def test_exception_does_not_block_other_agents(self, orchestrator, store):
        gc = GroupChat(
            group_id="grp-err",
            name="Error",
            members=[
                GroupMember(agent_id="a"),
                GroupMember(agent_id="b"),
            ],
            dispatch_mode="parallel",
            created_at=datetime.now(timezone.utc),
        )
        await store.create_group(gc)

        broken_runtime = MagicMock()

        async def _raise_astream(messages, session_id=None):
            raise RuntimeError("Agent A failed")
            yield  # noqa: make it an async generator

        broken_runtime.astream = _raise_astream

        _inject_runtime(orchestrator, "grp-err", "a", broken_runtime)
        _inject_runtime(orchestrator, "grp-err", "b", _make_fake_runtime("Reply from b"))

        events = []
        async for event in orchestrator.handle_message("grp-err", "hello", "user-1"):
            events.append(event)

        done_events = [e for e in events if e.get("event") == "agent_done"]
        error_events = [e for e in events if e.get("event") == "agent_error"]
        assert len(done_events) == 1
        assert len(error_events) == 1


class TestSerialDispatch:
    async def test_agents_called_in_priority_order(self, orchestrator, store):
        gc = GroupChat(
            group_id="grp-ser",
            name="Serial",
            members=[
                GroupMember(agent_id="b", priority=1),
                GroupMember(agent_id="a", priority=0),
            ],
            dispatch_mode="serial",
            created_at=datetime.now(timezone.utc),
        )
        await store.create_group(gc)

        call_order = []

        def _tracking_runtime(aid):
            runtime = MagicMock()

            async def _astream(messages, session_id=None):
                call_order.append(aid)
                yield _make_step_log(f"Reply from {aid}")

            runtime.astream = _astream
            return runtime

        _inject_runtime(orchestrator, "grp-ser", "a", _tracking_runtime("a"))
        _inject_runtime(orchestrator, "grp-ser", "b", _tracking_runtime("b"))

        async for _ in orchestrator.handle_message("grp-ser", "hello", "user-1"):
            pass

        assert call_order == ["a", "b"]


class TestDependencyDispatch:
    async def test_topological_order(self, orchestrator, store):
        gc = GroupChat(
            group_id="grp-dep",
            name="Dep",
            members=[
                GroupMember(agent_id="a", priority=0),
                GroupMember(agent_id="b", priority=1, depends_on=["a"]),
            ],
            dispatch_mode="dependency",
            created_at=datetime.now(timezone.utc),
        )
        await store.create_group(gc)

        call_order = []

        def _tracking_runtime(aid):
            runtime = MagicMock()

            async def _astream(messages, session_id=None):
                call_order.append(aid)
                yield _make_step_log(f"Reply from {aid}")

            runtime.astream = _astream
            return runtime

        _inject_runtime(orchestrator, "grp-dep", "a", _tracking_runtime("a"))
        _inject_runtime(orchestrator, "grp-dep", "b", _tracking_runtime("b"))

        async for _ in orchestrator.handle_message("grp-dep", "hello", "user-1"):
            pass

        assert call_order.index("a") < call_order.index("b")

    async def test_filtered_dependency_treated_as_satisfied(self, orchestrator, store):
        gc = GroupChat(
            group_id="grp-fdep",
            name="FilteredDep",
            members=[
                GroupMember(agent_id="a", receive_strategy=ReceiveStrategy.MENTION_ONLY),
                GroupMember(agent_id="b", depends_on=["a"]),
            ],
            dispatch_mode="dependency",
            created_at=datetime.now(timezone.utc),
        )
        await store.create_group(gc)

        _inject_runtime(orchestrator, "grp-fdep", "b", _make_fake_runtime("Reply from b"))

        events = []
        # "hello" does not @mention a, so a is filtered
        async for event in orchestrator.handle_message("grp-fdep", "hello", "user-1"):
            events.append(event)

        done_events = [e for e in events if e.get("event") == "agent_done"]
        assert len(done_events) == 1
        assert done_events[0]["agent_id"] == "b"


class TestMentionRouting:
    async def test_mention_only_triggered_by_mention(self, orchestrator, store):
        gc = GroupChat(
            group_id="grp-men",
            name="Mention",
            members=[
                GroupMember(agent_id="a", receive_strategy=ReceiveStrategy.MENTION_ONLY),
                GroupMember(agent_id="b", receive_strategy=ReceiveStrategy.MENTION_ONLY),
            ],
            created_at=datetime.now(timezone.utc),
        )
        await store.create_group(gc)

        _inject_runtime(orchestrator, "grp-men", "a", _make_fake_runtime("Reply"))

        events = []
        async for event in orchestrator.handle_message("grp-men", "help @a", "user-1"):
            events.append(event)

        # Only agent a should be called
        done_events = [e for e in events if e.get("event") == "agent_done"]
        assert len(done_events) == 1
        assert done_events[0]["agent_id"] == "a"


class TestCycleProtection:
    async def test_max_rounds_terminates(self, orchestrator, store):
        gc = GroupChat(
            group_id="grp-maxr",
            name="MaxRounds",
            members=[GroupMember(agent_id="a")],
            max_rounds=1,
            created_at=datetime.now(timezone.utc),
        )
        await store.create_group(gc)

        _inject_runtime(orchestrator, "grp-maxr", "a", _make_fake_runtime("Reply"))

        # First message — should work (round goes from 0 to 1)
        async for _ in orchestrator.handle_message("grp-maxr", "msg1", "user-1"):
            pass
        # Second message — should be blocked (round 1 >= max_rounds 1)
        events = []
        async for event in orchestrator.handle_message("grp-maxr", "msg2", "user-1"):
            events.append(event)

        error_events = [e for e in events if e.get("event") == "error"]
        assert len(error_events) == 1
        assert "max_rounds" in error_events[0]["message"]

    async def test_max_agent_depth_terminates(self, orchestrator, store):
        gc = GroupChat(
            group_id="grp-cycle",
            name="Cycle",
            members=[
                GroupMember(
                    agent_id="a",
                    receive_strategy=ReceiveStrategy.MENTION_ONLY,
                ),
                GroupMember(
                    agent_id="b",
                    receive_strategy=ReceiveStrategy.MENTION_ONLY,
                ),
            ],
            max_agent_depth=2,
            created_at=datetime.now(timezone.utc),
        )
        await store.create_group(gc)

        call_count = 0

        def _chain_runtime(aid):
            runtime = MagicMock()

            async def _astream(messages, session_id=None):
                nonlocal call_count
                call_count += 1
                other = "b" if aid == "a" else "a"
                yield _make_step_log(f"@{other} your turn")

            runtime.astream = _astream
            return runtime

        _inject_runtime(orchestrator, "grp-cycle", "a", _chain_runtime("a"))
        _inject_runtime(orchestrator, "grp-cycle", "b", _chain_runtime("b"))

        events = []
        # Only @a is mentioned, so only agent a is initially dispatched
        async for event in orchestrator.handle_message("grp-cycle", "start @a", "user-1"):
            events.append(event)

        # depth 0: a called (replies @b) → depth 1: b called (replies @a)
        # depth 1+1=2 is NOT < max_agent_depth(2), so chain stops
        assert call_count == 2


class TestConcurrencyLock:
    async def test_same_group_serialized(self, orchestrator, store):
        gc = GroupChat(
            group_id="grp-lock",
            name="Lock",
            members=[GroupMember(agent_id="a")],
            created_at=datetime.now(timezone.utc),
        )
        await store.create_group(gc)

        execution_log = []

        runtime = MagicMock()

        async def _slow_astream(messages, session_id=None):
            execution_log.append("start")
            await asyncio.sleep(0.05)
            execution_log.append("end")
            yield _make_step_log("done")

        runtime.astream = _slow_astream

        _inject_runtime(orchestrator, "grp-lock", "a", runtime)

        async def consume(msg):
            async for _ in orchestrator.handle_message("grp-lock", msg, "user-1"):
                pass

        await asyncio.gather(consume("msg1"), consume("msg2"))

        # With lock, calls should not interleave: start-end-start-end
        assert execution_log[0] == "start"
        assert execution_log[1] == "end"
        assert execution_log[2] == "start"
        assert execution_log[3] == "end"
