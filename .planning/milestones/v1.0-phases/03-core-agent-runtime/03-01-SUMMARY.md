---
phase: 03-core-agent-runtime
plan: "01"
subsystem: testing
tags: [pytest, pytest-asyncio, tdd, langgraph, langchain-core, red-state, test-stubs]

# Dependency graph
requires:
  - phase: 02-llm-provider-abstraction
    provides: AgentDefinition model, get_llm factory, dummy_api_keys fixture pattern
provides:
  - 32 test function stubs in RED state covering all Phase 3 requirements
  - tests/runtime/ package with conftest (stub_llm, make_definition, dummy_api_keys)
  - tests/tools/ package with fresh_registry fixture
  - Complete test contract for runtime.state, runtime.nodes, runtime.agent, tools.registry, tools.builtin
affects:
  - 03-02 (implements modules that make these tests GREEN)
  - 03-03 (builds on these tests for integration)
  - 03-04 (tools integration depends on registry tests)

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "TDD Wave 0: all test stubs written before any implementation module exists"
    - "stub_llm: AsyncMock with bind_tools returning self — allows node testing without real LLM"
    - "make_definition(): pure function (not fixture) so it can be called from non-fixture code in test files"
    - "fresh_registry: per-test ToolRegistry() instance avoids singleton state bleed between tests"
    - "dummy_api_keys: autouse monkeypatch fixture — matches providers/conftest.py established pattern"

key-files:
  created:
    - eeagentforge/tests/runtime/__init__.py
    - eeagentforge/tests/runtime/conftest.py
    - eeagentforge/tests/runtime/test_step_log.py
    - eeagentforge/tests/runtime/test_agent_state.py
    - eeagentforge/tests/runtime/test_nodes.py
    - eeagentforge/tests/runtime/test_agent.py
    - eeagentforge/tests/tools/__init__.py
    - eeagentforge/tests/tools/conftest.py
    - eeagentforge/tests/tools/test_registry.py
    - eeagentforge/tests/tools/test_builtin.py
    - eeagentforge/tests/tools/test_tool_error.py
  modified: []

key-decisions:
  - "make_definition() as function not fixture — allows direct call in test bodies (e.g. test_nodes.py calls it outside fixture scope)"
  - "stub_llm.bind_tools returns self — prevents AttributeError when reason_node calls llm_with_tools.ainvoke after binding tools"
  - "fresh_registry as per-test ToolRegistry() instance — avoids singleton contamination between registry tests"
  - "tests reference eeagentforge.runtime.nodes.build_nodes — returns (reason_node, tool_node) tuple enabling isolated node testing"

patterns-established:
  - "Pattern: build_nodes(llm, tools, definition) -> (reason_node, tool_node) — both nodes as a tuple for isolated unit testing"
  - "Pattern: test files import make_definition from tests.runtime.conftest — function accessible across test packages"
  - "Pattern: all async test functions use bare async def (no @pytest.mark.asyncio) — asyncio_mode=auto handles it"

requirements-completed:
  - RUNTIME-01
  - RUNTIME-02
  - RUNTIME-03
  - RUNTIME-05
  - TOOLS-01
  - TOOLS-02
  - TOOLS-03

# Metrics
duration: 3min
completed: "2026-04-02"
---

# Phase 03 Plan 01: Core Agent Runtime — TDD Wave 0 (RED Test Scaffolding)

**11 test files with 32 test stubs establish RED state for all Phase 3 requirements (RUNTIME-01 through RUNTIME-05, TOOLS-01 through TOOLS-03) — all fail with ModuleNotFoundError on eeagentforge.runtime and eeagentforge.tools**

## Performance

- **Duration:** 3 min
- **Started:** 2026-04-02T03:34:54Z
- **Completed:** 2026-04-02T03:37:48Z
- **Tasks:** 2
- **Files modified:** 11

## Accomplishments

- Created complete test contract for runtime layer before any implementation exists
- 32 test functions covering all 7 Phase 3 requirements (RUNTIME-01/02/03/05, TOOLS-01/02/03)
- Established fixture patterns: stub_llm, make_definition, fresh_registry, dummy_api_keys
- Confirmed RED state: `uv run pytest tests/runtime/ tests/tools/ -x -q` exits non-zero with ModuleNotFoundError

## Task Commits

Each task was committed atomically:

1. **Task 1: runtime test package + StepLog + AgentState stubs** - `e73365c` (test)
2. **Task 2: node, agent, and tool test stubs** - `98b3f56` (test)

## Files Created/Modified

- `eeagentforge/tests/runtime/__init__.py` — runtime test package init (empty)
- `eeagentforge/tests/runtime/conftest.py` — stub_llm, make_definition, make_llm_result, dummy_api_keys fixtures
- `eeagentforge/tests/runtime/test_step_log.py` — 5 tests: StepLog 8-field contract (RUNTIME-05)
- `eeagentforge/tests/runtime/test_agent_state.py` — 4 tests: AgentState TypedDict shape (3 fields)
- `eeagentforge/tests/runtime/test_nodes.py` — 4 tests: reason_node + tool_node isolation (RUNTIME-01/02/03)
- `eeagentforge/tests/runtime/test_agent.py` — 4 tests: AgentRuntime.arun() end-to-end (RUNTIME-01/02/03/04 stub)
- `eeagentforge/tests/tools/__init__.py` — tools test package init (empty)
- `eeagentforge/tests/tools/conftest.py` — fresh_registry fixture
- `eeagentforge/tests/tools/test_registry.py` — 5 tests: ToolRegistry register/get/whitelist (TOOLS-01/03)
- `eeagentforge/tests/tools/test_builtin.py` — 8 tests: echo and calculator correctness (TOOLS-02/03)
- `eeagentforge/tests/tools/test_tool_error.py` — 2 tests: tool exception as observation string (RUNTIME-03)

## Decisions Made

- `make_definition()` implemented as a plain function (not a pytest fixture) so test bodies in test_nodes.py and test_tool_error.py can call it directly without fixture injection
- `stub_llm.bind_tools.return_value = mock` ensures that when `build_nodes` calls `llm.bind_tools(tools)`, the returned object still has `ainvoke` — prevents AttributeError at node construction time
- Test files reference `eeagentforge.runtime.nodes.build_nodes` (returns tuple) rather than importing nodes as functions — this enables clean isolation of reason_node vs tool_node in tests

## Deviations from Plan

None — plan executed exactly as written. All 11 files created with exact content specified. 32 test functions written (plan required >= 28).

## Issues Encountered

None — all dependencies already installed, asyncio_mode=auto already configured, dummy_api_keys pattern already established in Phase 2.

## User Setup Required

None — no external service configuration required.

## Next Phase Readiness

- Plan 02 implements `eeagentforge/runtime/state.py` (StepLog + AgentState), `eeagentforge/runtime/nodes.py` (build_nodes), `eeagentforge/runtime/agent.py` (AgentRuntime), `eeagentforge/tools/registry.py` (ToolRegistry), `eeagentforge/tools/builtin/echo.py`, `eeagentforge/tools/builtin/calculator.py`
- All test contracts are locked — Plan 02 must satisfy the 32 RED tests
- No blockers: all runtime dependencies (langgraph 1.1.4, langchain-core 1.2.24) confirmed installed

---
*Phase: 03-core-agent-runtime*
*Completed: 2026-04-02*

## Self-Check: PASSED

All 12 files exist. All 2 task commits (e73365c, 98b3f56) verified in git log.
