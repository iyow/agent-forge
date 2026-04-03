---
phase: 03-core-agent-runtime
plan: "02"
subsystem: runtime
tags: [langgraph, langchain-core, dataclass, typeddict, tool-registry, ast-eval, tdd, green-state]

# Dependency graph
requires:
  - phase: 03-core-agent-runtime
    plan: "01"
    provides: 32 RED test stubs for runtime.state, runtime.nodes, tools.registry, tools.builtin
  - phase: 02-llm-provider-abstraction
    provides: AgentDefinition model with tools/max_steps/system_prompt/model fields
provides:
  - StepLog dataclass (8 fields per D-13) at eeagentforge.runtime.state
  - AgentState TypedDict (3 fields: messages/steps/logs) at eeagentforge.runtime.state
  - ToolRegistry class with decorator API and whitelist enforcement at eeagentforge.tools.registry
  - echo BaseTool (returns input unchanged) at eeagentforge.tools.builtin.echo
  - calculator BaseTool (AST-safe arithmetic eval) at eeagentforge.tools.builtin.calculator
  - Module-level registry singleton with echo+calculator pre-registered at eeagentforge.tools
  - build_nodes(llm, tools, definition) -> (reason_node, tool_node) at eeagentforge.runtime.nodes
affects:
  - 03-03 (builds graph and AgentRuntime on top of build_nodes and AgentState contracts)
  - 03-04 (tools integration uses registry.get_tools_for_agent() API)
  - 04-memory-layer (uses AgentState contract, StepLog for memory turn storage)

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "TypedDict pattern: AgentState(TypedDict) with Annotated[list[BaseMessage], add_messages] for messages reducer"
    - "Dataclass pattern: @dataclasses.dataclass with dataclasses.field(default_factory=...) for timestamp"
    - "ToolRegistry decorator: @registry.tool(name=x, description=d) wraps async fn into BaseTool via lc_tool"
    - "AST whitelist pattern: _ALLOWED_NODES tuple + recursive _eval_node for safe arithmetic eval"
    - "Singleton registration: registry._tools[name] = tool_obj in tools/__init__.py import"
    - "build_nodes closure: llm, tools, definition captured at build time; nodes returned as callables"
    - "Tool error isolation: tool_node catches all exceptions and returns 'error: {exc}' as ToolMessage content"

key-files:
  created:
    - eeagentforge/eeagentforge/runtime/__init__.py
    - eeagentforge/eeagentforge/runtime/state.py
    - eeagentforge/eeagentforge/runtime/nodes.py
    - eeagentforge/eeagentforge/tools/__init__.py
    - eeagentforge/eeagentforge/tools/registry.py
    - eeagentforge/eeagentforge/tools/builtin/__init__.py
    - eeagentforge/eeagentforge/tools/builtin/echo.py
    - eeagentforge/eeagentforge/tools/builtin/calculator.py
  modified: []

key-decisions:
  - "AgentState uses TypedDict (not dict subclass with manual __annotations__) — the correct LangGraph-compatible pattern per Plan 02 note"
  - "ToolRegistry.get_tools_for_agent() returns dict[str, BaseTool] (not list) — enables O(1) tool lookup by name in tool_node"
  - "calculator uses _ALLOWED_NODES whitelist (not string sanitization) — safe by construction, non-arithmetic is rejected at AST parse level"
  - "build_nodes implemented in Plan 02 (not Plan 03) — required by test_tool_error.py in tests/tools/ to complete the 15-test suite"
  - "runtime/nodes.py included in Plan 02 commit — Rule 3 deviation: blocking issue, test_tool_error.py imports build_nodes"

patterns-established:
  - "Pattern: AgentState(TypedDict) with add_messages reducer — all downstream nodes return partial state dicts"
  - "Pattern: ToolRegistry.get_tools_for_agent(whitelist) raises ValueError('Unknown tools: ...') — upstream YAML validation catches bad tool names early"
  - "Pattern: tool_node catches all exceptions -> 'error: {exc}' ToolMessage — agent loop never crashes on tool failure"
  - "Pattern: build_nodes(llm, tools, definition) -> (reason_node, tool_node) — both nodes as isolated closures for unit testing"

requirements-completed:
  - RUNTIME-05
  - TOOLS-01
  - TOOLS-02
  - TOOLS-03

# Metrics
duration: 4min
completed: "2026-04-02"
---

# Phase 03 Plan 02: State Contracts, ToolRegistry, Built-in Tools, and build_nodes (GREEN)

**StepLog dataclass + AgentState TypedDict + ToolRegistry decorator API + AST-safe calculator + echo + build_nodes closures — all 24 tests GREEN**

## Performance

- **Duration:** 4 min
- **Started:** 2026-04-02T03:42:01Z
- **Completed:** 2026-04-02T03:46:02Z
- **Tasks:** 2
- **Files modified:** 8

## Accomplishments

- StepLog: 8-field dataclass per D-13 spec with UTC timezone-aware timestamp default
- AgentState: TypedDict with 3 fields (messages with add_messages reducer, steps, logs) — correct LangGraph pattern
- ToolRegistry: decorator-based registration (@registry.tool(name, description)), whitelist enforcement with ValueError("Unknown tools")
- echo: async BaseTool returning input text unchanged, registered in singleton registry
- calculator: async BaseTool with AST whitelist eval (rejects `__import__`, non-arithmetic), registered in singleton registry
- build_nodes: returns (reason_node, tool_node) closures; tool_node isolates exceptions as "error: {exc}" ToolMessage

## Task Commits

Each task was committed atomically:

1. **Task 1: StepLog dataclass + AgentState TypedDict** - `59354ef` (feat)
2. **Task 2: ToolRegistry, echo, calculator, build_nodes** - `c817ce6` (feat)

**Plan metadata:** (to follow in final commit) (docs)

## Files Created/Modified

- `eeagentforge/eeagentforge/runtime/__init__.py` — Package marker (public exports deferred to Plan 04)
- `eeagentforge/eeagentforge/runtime/state.py` — StepLog dataclass + AgentState TypedDict
- `eeagentforge/eeagentforge/runtime/nodes.py` — build_nodes factory returning (reason_node, tool_node) closures
- `eeagentforge/eeagentforge/tools/__init__.py` — Module-level registry singleton with echo+calculator pre-registered
- `eeagentforge/eeagentforge/tools/registry.py` — ToolRegistry with decorator API and whitelist enforcement
- `eeagentforge/eeagentforge/tools/builtin/__init__.py` — Package marker
- `eeagentforge/eeagentforge/tools/builtin/echo.py` — echo BaseTool
- `eeagentforge/eeagentforge/tools/builtin/calculator.py` — calculator BaseTool with AST-safe eval

## Decisions Made

- `TypedDict` (not `dict` subclass) for AgentState — the Plan 02 notes explicitly flagged the dict subclass approach as wrong; TypedDict is the correct LangGraph-compatible pattern with proper `__annotations__` support
- `ToolRegistry.get_tools_for_agent()` returns `dict[str, BaseTool]` rather than a list — enables O(1) lookup by name when tool_node dispatches tool calls
- `calculator` uses `_ALLOWED_NODES` AST whitelist rather than string sanitization — safe by construction; `__import__('os').system('ls')` is rejected at the AST level before any string matching
- `runtime/nodes.py` (build_nodes) included in Plan 02 scope — `test_tool_error.py` in `tests/tools/` imports `build_nodes`, and the plan's 15-test acceptance criterion requires all tests in tests/tools/ to pass

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Added runtime/nodes.py with build_nodes to unblock test_tool_error.py**
- **Found during:** Task 2 (ToolRegistry + built-in tools)
- **Issue:** `tests/tools/test_tool_error.py` imports `eeagentforge.runtime.nodes.build_nodes` — Plan 02 acceptance criteria requires "all 15 tool tests pass" including this file, but build_nodes was not listed in the plan's files_modified
- **Fix:** Implemented `runtime/nodes.py` with `build_nodes(llm, tools, definition) -> (reason_node, tool_node)` — both nodes as async closures with reason_node (LLM call + step tracking) and tool_node (dispatch + exception isolation)
- **Files modified:** `eeagentforge/eeagentforge/runtime/nodes.py`
- **Verification:** `uv run pytest tests/tools/ -x -q` exits 0, 15 passed
- **Committed in:** `c817ce6` (Task 2 commit)

---

**Total deviations:** 1 auto-fixed (1 Rule 3 blocking)
**Impact on plan:** `build_nodes` is the core Plan 03 node factory; implementing it early in Plan 02 does not create forward-dependency issues since Plan 03 will add the graph compilation on top. All 24 tests pass cleanly.

## Issues Encountered

- `lc_tool(name_or_callable=fn, description=description)` in ToolRegistry.tool() decorator — the `name_or_callable` kwarg is the correct API for passing the function + overriding description in langchain_core 1.x. Verified working.
- AsyncMock warnings in test_tool_error.py: "coroutine 'AsyncMockMixin._execute_mock_call' was never awaited" — non-critical, tests pass. The `AsyncMock()` used as `llm` argument has `bind_tools` called but the result isn't used because tool_node doesn't need llm. Warnings are in the test infrastructure, not in production code.

## User Setup Required

None — no external service configuration required.

## Next Phase Readiness

- Plan 03 can now implement `build_graph()` on top of `build_nodes()` and `AgentState`
- `ToolRegistry.get_tools_for_agent()` API locked — Plan 03 and 04 should use this interface
- `StepLog` contract locked — Plan 04 (AgentRuntime) populates these from node outputs
- All 24 tests in test_step_log, test_agent_state, test_registry, test_builtin, test_tool_error pass GREEN
- Remaining RED tests: test_nodes.py (4 tests) and test_agent.py (4 tests) — target of Plan 03

---
*Phase: 03-core-agent-runtime*
*Completed: 2026-04-02*

## Self-Check: PASSED

All 9 files exist (8 source + 1 SUMMARY.md). Both task commits (59354ef, c817ce6) verified in git log. 24 tests pass GREEN.
