---
phase: 04-memory-integration
plan: "01"
subsystem: testing
tags: [pytest, tdd, mem0, memory, structured-output, asyncmock, langgraph]

# Dependency graph
requires:
  - phase: 03-core-agent-runtime
    provides: AgentRuntime.arun(), build_nodes(), StepLog, AgentState — all consumed by new tests
  - phase: 01-config-foundation
    provides: AgentDefinition, MemoryConfig models — used in test fixtures
provides:
  - RED test scaffolds for Phase 4 memory integration (MEMORY-02 through MEMORY-05)
  - RED test scaffolds for RUNTIME-04 structured output
  - mock_memory AsyncMock fixture in tests/memory/conftest.py
  - make_persistent_definition() helper for persistent-strategy AgentDefinition
affects:
  - 04-02: memory module implementation must satisfy test contracts in tests/memory/
  - 04-04: output_schema post-processing must satisfy tests in tests/runtime/test_structured_output.py

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "AsyncMock stub for mem0 AsyncMemory — patches search() and add() methods independently"
    - "make_persistent_definition() as plain helper function (not fixture) — callable in test bodies outside fixture scope, consistent with make_definition() pattern from Phase 3"
    - "RED import pattern: test modules import from not-yet-existing eeagentforge.memory.manager at module level — ensures ImportError at collection time, not at test run time"

key-files:
  created:
    - eeagentforge/tests/memory/__init__.py
    - eeagentforge/tests/memory/conftest.py
    - eeagentforge/tests/memory/test_memory_search.py
    - eeagentforge/tests/memory/test_memory_isolation.py
    - eeagentforge/tests/memory/test_memory_none.py
    - eeagentforge/tests/runtime/test_structured_output.py
  modified: []

key-decisions:
  - "mock_memory.search.return_value uses dict with 'results' list — matches verified mem0 1.0.x API shape from 04-RESEARCH.md"
  - "test_memory_none.py tests use memory=None explicitly in build_nodes() calls — mirrors get_memory() return value for none/session_only strategies, not a mock injection"
  - "test_structured_output.py tests that currently pass (test_no_output_schema_returns_string, test_structured_output_does_not_affect_logs) validate Phase 3 behavior is preserved — gives Plan 04-04 a safety net"
  - "tests/memory/ imports are at module level (not inside test functions) — ensures collection-time ImportError, not assertion-time failure"

patterns-established:
  - "Memory test conftest pattern: dummy_api_keys autouse + mock_memory fixture + make_persistent_definition() helper — mirrors tests/runtime/conftest.py structure"

requirements-completed:
  - MEMORY-01
  - MEMORY-02
  - MEMORY-03
  - MEMORY-04
  - MEMORY-05
  - RUNTIME-04

# Metrics
duration: 3min
completed: 2026-04-03
---

# Phase 04 Plan 01: Memory RED Test Scaffolds Summary

**6 RED test files establishing TDD contracts for mem0 persistent memory (MEMORY-02 to MEMORY-05) and structured output (RUNTIME-04) — all memory tests fail with ModuleNotFoundError, 2 structured output tests fail with AssertionError**

## Performance

- **Duration:** 3 min
- **Started:** 2026-04-03T02:47:16Z
- **Completed:** 2026-04-03T02:50:02Z
- **Tasks:** 2
- **Files modified:** 6

## Accomplishments

- Created `tests/memory/` package with conftest, 3 test files (9 total test functions covering MEMORY-02 through MEMORY-05)
- All 3 memory test files fail at collection time with `ModuleNotFoundError: No module named 'eeagentforge.memory'` — confirmed RED state
- Created `tests/runtime/test_structured_output.py` with 4 tests: 2 GREEN (Phase 3 behavior preserved), 2 RED (output_schema not yet implemented) — matches expected state

## Task Commits

Each task was committed atomically:

1. **Task 1: Create tests/memory/ package with conftest and test stubs** - `cbd56f8` (test)
2. **Task 2: Create tests/runtime/test_structured_output.py (RED)** - `d087a0c` (test)

_Note: TDD plan — both tasks are RED state test creation (no GREEN/REFACTOR commits in this plan)_

## Files Created/Modified

- `eeagentforge/tests/memory/__init__.py` - Python package marker
- `eeagentforge/tests/memory/conftest.py` - mock_memory AsyncMock fixture + make_persistent_definition() helper + dummy_api_keys autouse
- `eeagentforge/tests/memory/test_memory_search.py` - MEMORY-02 (persistent recall) + MEMORY-03 (top_k limit) RED tests
- `eeagentforge/tests/memory/test_memory_isolation.py` - MEMORY-04 (agent_id isolation) RED test
- `eeagentforge/tests/memory/test_memory_none.py` - MEMORY-05 (none/session_only zero mem0 calls) RED tests
- `eeagentforge/tests/runtime/test_structured_output.py` - RUNTIME-04 structured output tests (2 RED, 2 GREEN)

## Decisions Made

- `mock_memory.search.return_value` uses `{"results": [...]}` dict — matches verified mem0 1.0.x API shape from 04-RESEARCH.md
- `test_memory_none.py` tests pass `memory=None` explicitly to `build_nodes()` — mirrors `get_memory()` return value for none/session_only strategies; does not inject mock_memory into the node (would bypass the test purpose)
- Module-level imports from `eeagentforge.memory.manager` — ensures collection-time ImportError, not assertion-time failure; all memory tests collected together will all fail immediately
- Phase 3 behavior tests (`test_no_output_schema_returns_string`, `test_structured_output_does_not_affect_logs`) are intentionally GREEN — they serve as regression guards for Plan 04-04

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- RED test contracts are locked. Plan 04-02 (memory module implementation) must create `eeagentforge/memory/__init__.py` and `eeagentforge/memory/manager.py` with `get_memory()` and `TOP_K=5` to turn memory tests GREEN.
- Plan 04-04 (structured output implementation) must add `with_structured_output()` post-processing to `AgentRuntime.arun()` to turn the 2 RED structured output tests GREEN.
- The `build_nodes()` signature must be extended to accept `memory: Optional[Any] = None` in Plan 04-02/04-03 for memory injection tests to pass.

---
*Phase: 04-memory-integration*
*Completed: 2026-04-03*

## Self-Check: PASSED

- FOUND: eeagentforge/tests/memory/__init__.py
- FOUND: eeagentforge/tests/memory/conftest.py
- FOUND: eeagentforge/tests/memory/test_memory_search.py
- FOUND: eeagentforge/tests/memory/test_memory_isolation.py
- FOUND: eeagentforge/tests/memory/test_memory_none.py
- FOUND: eeagentforge/tests/runtime/test_structured_output.py
- FOUND: .planning/phases/04-memory-integration/04-01-SUMMARY.md
- FOUND commit: cbd56f8 (Task 1)
- FOUND commit: d087a0c (Task 2)
