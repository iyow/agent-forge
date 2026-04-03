---
phase: "06-fastapi-api-streaming"
plan: "03"
subsystem: "api-streaming"
tags: ["fastapi", "sse", "streaming", "astream", "langgraph", "tdd", "green"]
dependency_graph:
  requires: ["06-02", "05-03"]
  provides: ["AgentRuntime.astream()", "SSE chat endpoint", "API-01", "API-04"]
  affects: ["06-04 (WebSocket or further streaming work)"]
tech_stack:
  added: []
  patterns:
    - "astream_events(version='v2') for LangGraph 1.x streaming"
    - "AsyncGenerator on AgentRuntime for SSE source"
    - "StreamingResponse with media_type=text/event-stream"
    - "registry.get() before entering async generator (Pitfall 6 guard)"
    - "_last_session_id instance state for post-generator session_id retrieval"
    - "stub_astream fixture registers echo-agent in registry for test context"
key_files:
  created: []
  modified:
    - eeagentforge/eeagentforge/runtime/agent.py
    - eeagentforge/eeagentforge/api/routers/agents.py
    - eeagentforge/tests/api/conftest.py
decisions:
  - "astream_events(version='v2') required for LangGraph 1.x — on_chain_end filter on reason_node yields StepLog objects"
  - "_last_session_id stored as instance variable in __init__ so chat route can read session_id after generator exhausts"
  - "registry.get() called before event_generator() entry — KeyError inside async generator causes silent partial 200 responses (Pitfall 6)"
  - "stub_astream fixture updated to register echo-agent in registry — ASGITransport test context does not trigger lifespan so registry is empty without this"
  - "datetime.isoformat() for timestamp serialization — json.dumps(dataclasses.asdict()) fails on datetime objects without custom encoder (Pitfall 3)"
  - "UUID4 fallback for session_id in done event — if _last_session_id is empty string after stub call, generate a new UUID4"
metrics:
  duration: "~12 minutes"
  completed_date: "2026-04-02"
  tasks_completed: 2
  files_modified: 3
---

# Phase 06 Plan 03: AgentRuntime.astream() and SSE Chat Endpoint Summary

AgentRuntime.astream() async generator using LangGraph astream_events(v2) + FastAPI StreamingResponse SSE chat endpoint making all 10 API tests GREEN.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Add AgentRuntime.astream() method | d506fd4 | eeagentforge/runtime/agent.py |
| 2 | Implement SSE chat endpoint | ae09d7d | eeagentforge/api/routers/agents.py, tests/api/conftest.py |

## What Was Built

**Task 1 — AgentRuntime.astream():**

Added `async def astream(self, messages, session_id=None)` as an async generator method on `AgentRuntime`:

- Uses `self._graph.astream_events(version="v2")` — the LangGraph 1.x API for streaming node events
- Filters `on_chain_end` events from `reason_node` to yield `StepLog` objects in real time
- Auto-generates UUID4 for `session_id` if None (consistent with `arun()` behavior)
- Stores `self._last_session_id = session_id` so the chat route can read it after generator exhausts
- Added `self._last_session_id: str = ""` initialization in `__init__` after `self._checkpointer`
- `inspect.isasyncgenfunction(AgentRuntime.astream)` returns `True`

**Task 2 — SSE Chat Endpoint:**

Replaced the 501 stub `chat()` route with full SSE `StreamingResponse` implementation:

- `registry.get(agent_id)` called BEFORE entering `event_generator()` — 404 returned immediately for unknown agents (Pitfall 6 guard)
- `event_generator()` is an async generator that calls `AgentFactory.build_from_definition()` + `runtime.astream()`
- Each StepLog yields: `event: step\ndata: {json}\n\n` with `timestamp.isoformat()` serialization (Pitfall 3)
- After generator exhausts: `event: done\ndata: {answer, session_id, total_steps}\n\n`
- Answer derived from last StepLog where `tool_name is None`; fallback to last step reasoning (Pitfall 2)
- `_last_session_id` read from runtime after exhaustion; UUID4 fallback if empty
- `StreamingResponse(event_generator(), media_type="text/event-stream")` with `Cache-Control: no-cache` and `X-Accel-Buffering: no` headers

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2 - Missing Critical Functionality] stub_astream fixture must register echo-agent in registry**
- **Found during:** Task 2 — first test run after implementing the chat endpoint
- **Issue:** `test_chat_returns_response` calls `POST /agents/echo-agent/chat` and expects 200. The implementation correctly calls `registry.get("echo-agent")` before the generator. However, `ASGITransport` in httpx 0.28.1 does NOT trigger FastAPI lifespan events — the `registry.scan_dir("agents/")` in the lifespan context manager never runs, leaving the registry empty. Registry lookup raises `KeyError` → 404 returned instead of 200 SSE.
- **Fix:** Updated `stub_astream` fixture in `tests/api/conftest.py` to register `echo-agent` directly into `registry._agents` before the test, and clean up after with `registry._agents.pop("echo-agent", None)`.
- **Files modified:** `eeagentforge/tests/api/conftest.py`
- **Commit:** ae09d7d

## Verification Evidence

```
# All 10 API tests GREEN
$ uv run pytest tests/api/test_agents.py -v
tests/api/test_agents.py::test_list_agents PASSED
tests/api/test_agents.py::test_get_agent_not_found PASSED
tests/api/test_agents.py::test_register_agent PASSED
tests/api/test_agents.py::test_register_agent_duplicate_returns_409 PASSED
tests/api/test_agents.py::test_register_agent_invalid_yaml_returns_422 PASSED
tests/api/test_agents.py::test_chat_returns_response PASSED
tests/api/test_agents.py::test_chat_sse_streams PASSED
tests/api/test_agents.py::test_chat_done_event_has_session_id PASSED
tests/api/test_agents.py::test_chat_unknown_agent_returns_404 PASSED
tests/api/test_agents.py::test_docs_available PASSED
10 passed in 0.47s

# Non-API suite no regression
$ uv run pytest tests/ -q --ignore=tests/api/
82 passed, 4 warnings in 0.77s

# astream is async generator function
$ uv run python -c "import inspect; from eeagentforge.runtime.agent import AgentRuntime; print('isasyncgenfunction:', inspect.isasyncgenfunction(AgentRuntime.astream))"
isasyncgenfunction: True
```

## Known Stubs

None — all plan goals achieved. The SSE chat endpoint is fully implemented and all 10 tests pass.

## Self-Check: PASSED

Files verified:
- [x] eeagentforge/eeagentforge/runtime/agent.py — contains astream(), _last_session_id, astream_events, version="v2", on_chain_end, reason_node
- [x] eeagentforge/eeagentforge/api/routers/agents.py — contains StreamingResponse, media_type="text/event-stream", event: step, event: done, no status_code=501 in chat function
- [x] eeagentforge/tests/api/conftest.py — stub_astream registers echo-agent
- [x] .planning/phases/06-fastapi-api-streaming/06-03-SUMMARY.md — this file

Commits verified:
- [x] d506fd4 — feat(06-03): add AgentRuntime.astream() async generator method
- [x] ae09d7d — feat(06-03): implement SSE chat endpoint and make all 10 API tests GREEN
