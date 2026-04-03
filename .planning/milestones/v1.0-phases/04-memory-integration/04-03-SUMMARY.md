---
phase: 04-memory-integration
plan: "03"
subsystem: memory
tags: [mem0, langgraph, nodes, memory-injection, tdd]

# Dependency graph
requires:
  - phase: 04-memory-integration
    plan: "02"
    provides: get_memory() factory, TOP_K constant, mem0 AsyncMemory lazy import
  - phase: 03-core-agent-runtime
    provides: build_nodes(), build_graph(), AgentState, StepLog
provides:
  - build_nodes() with memory: Optional[Any] = None parameter
  - reason_node with search-before-LLM + add-after-LLM memory injection
  - build_graph() passing memory through to build_nodes()
affects:
  - 04-04: structured output post-processing (next plan)

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Lazy import TOP_K inside build_nodes body when memory is not None — zero import cost for non-persistent agents"
    - "agent_id captured as closure variable in build_nodes — mem0 isolation per D-06 without passing agent_id into reason_node signature"
    - "memory_messages list injected between system_prompt SystemMessage and conversation messages — D-10 position"
    - "try/except Exception (broad) around both memory.search and memory.add — never crash agent on mem0 failures"
    - "user_content captured once from first HumanMessage in state — reused for both search query and add turn storage"

key-files:
  created: []
  modified:
    - eeagentforge/eeagentforge/runtime/nodes.py
    - eeagentforge/eeagentforge/runtime/graph.py

key-decisions:
  - "TOP_K lazy import inside build_nodes when memory is not None — avoids circular import and keeps TOP_K off critical path for non-memory agents"
  - "user_content initialized to empty string before memory block — reused later in memory.add condition without re-iterating messages"
  - "graph.py memory parameter placed after checkpointer — existing callers using positional args unaffected; only keyword callers need updating"
  - "Both pre-existing structured output tests were already RED before this plan (test_structured_output_returns_pydantic_model, test_structured_output_calls_with_structured_output) — confirmed by git stash baseline check; not caused by this plan"

# Metrics
duration: 8min
completed: 2026-04-03
---

# Phase 04 Plan 03: Memory Injection into ReAct Loop Summary

**Memory injection wired into reason_node: search before LLM call + add after response, with try/except guards — 7 memory tests turned GREEN**

## Performance

- **Duration:** 8 min
- **Started:** 2026-04-03T02:57:27Z
- **Completed:** 2026-04-03T03:05:00Z
- **Tasks:** 2
- **Files modified:** 2

## Accomplishments

- Extended `build_nodes()` signature with `memory: Optional[Any] = None` (backward-compatible)
- Captured `agent_id = definition.agent_id` as closure variable for mem0 per-agent isolation
- Lazy import of `TOP_K` inside `build_nodes` body when `memory is not None`
- `reason_node` now searches memories before LLM call: extracts first HumanMessage, calls `memory.search(query=..., agent_id=agent_id, limit=TOP_K)`, injects results as `SystemMessage(content="Relevant memories:\n- ...")` between system_prompt and conversation messages
- Empty search results (`{"results": []}`) produce no SystemMessage injection
- `reason_node` stores turn after LLM responds: `memory.add(messages=[{"role":"user",...},{"role":"assistant",...}], agent_id=agent_id)`
- Both `memory.search` and `memory.add` failures caught with `except Exception` — log warning, agent continues
- Extended `build_graph()` with `memory: Optional[Any] = None` parameter, passed through to `build_nodes()`
- All 7 memory tests GREEN (test_memory_search: 3, test_memory_none: 3, test_memory_isolation: 1)
- All 19 previously-passing Phase 3 runtime tests still pass

## Task Commits

1. **Task 1: Extend build_nodes() with memory injection in reason_node** — `717be39`
2. **Task 2: Extend build_graph() to accept and pass memory parameter** — `a80860a`

## Files Created/Modified

- `eeagentforge/eeagentforge/runtime/nodes.py` — memory injection logic: search + inject + add, try/except guards, logging, HumanMessage import, Optional import
- `eeagentforge/eeagentforge/runtime/graph.py` — memory parameter added to build_graph, passed to build_nodes

## Decisions Made

- Lazy import of `TOP_K` inside `build_nodes` conditional block — consistent with memory.manager lazy import pattern from Plan 04-02
- `user_content` initialized to `""` before the memory block, reused in the post-LLM `memory.add` condition — avoids scanning messages twice
- `memory` parameter appended after `checkpointer` in `build_graph` — positional call sites (none exist for `checkpointer`) unaffected; only keyword callers

## Deviations from Plan

### Auto-fixed Issues

None — plan executed exactly as written.

### Notes

The two pre-existing RED structured output tests (`test_structured_output_returns_pydantic_model`, `test_structured_output_calls_with_structured_output`) were confirmed as pre-existing via `git stash` baseline check — they failed identically before any changes in this plan. These are RUNTIME-04 tests waiting for Plan 04-04.

## Known Stubs

None — memory injection fully wired. No placeholder data flows to UI.

## Next Phase Readiness

- Plan 04-04 must implement `output_schema` post-processing in `AgentRuntime.arun()` to turn the 2 RED structured output tests GREEN

## Self-Check: PASSED

- FOUND: eeagentforge/eeagentforge/runtime/nodes.py
- FOUND: eeagentforge/eeagentforge/runtime/graph.py
- FOUND: .planning/phases/04-memory-integration/04-03-SUMMARY.md
- FOUND commit: 717be39 (Task 1 — nodes.py)
- FOUND commit: a80860a (Task 2 — graph.py)
- `uv run pytest tests/memory/ -v`: 7 passed
- `uv run pytest tests/runtime/ tests/memory/ --deselect tests/runtime/test_structured_output.py`: 26 passed

---
*Phase: 04-memory-integration*
*Completed: 2026-04-03*
