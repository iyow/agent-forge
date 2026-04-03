---
phase: "06-fastapi-api-streaming"
plan: "02"
subsystem: "api"
tags: ["fastapi", "crud", "rest-api", "agent-registry", "yaml-parsing"]
dependency_graph:
  requires: ["06-01", "05-03", "01-01"]
  provides: ["CRUD agent management API", "from_yaml_string() classmethod", "build_from_definition() static method"]
  affects: ["06-03 (chat SSE endpoint depends on these routes being complete)"]
tech_stack:
  added: []
  patterns: ["JSONResponse for raw D-15 error format (not HTTPException)", "from_yaml_string() for string YAML parsing without temp files"]
key_files:
  created: []
  modified:
    - eeagentforge/eeagentforge/config/models.py
    - eeagentforge/eeagentforge/factory/factory.py
    - eeagentforge/eeagentforge/api/routers/agents.py
    - eeagentforge/tests/config/test_models.py
    - eeagentforge/tests/factory/test_factory.py
decisions:
  - "JSONResponse over HTTPException for D-15 error format — FastAPI wraps HTTPException.detail in {detail: ...} which breaks raw error format requirement"
  - "_error_response() helper function — uniform D-15 error format across all routes without code duplication"
  - "registry._agents direct dict access for POST /agents — avoids re-reading YAML from disk since definition is already validated in memory"
metrics:
  duration: "~15 minutes"
  completed: "2026-04-02"
  tasks_completed: 2
  files_modified: 5
---

# Phase 06 Plan 02: CRUD Agent Management Routes Summary

**One-liner:** FastAPI CRUD routes for agent management using JSONResponse for raw D-15 error format with from_yaml_string() for in-memory YAML parsing.

## Tasks Completed

### Task 1: Add AgentDefinition.from_yaml_string() and AgentFactory.build_from_definition()

**Status:** COMPLETE

Added two surgical methods to existing classes:

- `AgentDefinition.from_yaml_string(yaml_str: str) -> AgentDefinition` — parses a YAML string directly into an AgentDefinition without creating a temp file. Uses `yaml.safe_load()` (security requirement). Raises `ValueError` for invalid YAML syntax, non-mapping content, or validation failures.
- `AgentFactory.build_from_definition(definition, llm=None, checkpointer=None) -> AgentRuntime` — creates an AgentRuntime from an already-loaded AgentDefinition, skipping the YAML file read step.

**Commits:**
- `cdfbacd` — RED tests for both methods
- `e1b2229` — GREEN implementation of both methods

**Verification:** 13/13 config model tests pass, 6/6 factory tests pass.

### Task 2: Implement CRUD agent routes

**Status:** COMPLETE

Replaced stub `agents.py` with full CRUD implementation:

- `GET /agents/` — returns all registered agents as `list[AgentSummary]` (200)
- `GET /agents/{agent_id}` — returns full `AgentDefinition.model_dump()` or 404 (agent_not_found)
- `POST /agents/` — parses YAML string, checks duplicates, stores in registry, returns 201 or 409/422
- `DELETE /agents/{agent_id}` — unregisters agent, returns 204 or 404
- `POST /agents/{agent_id}/chat` — remains 501 stub for Plan 03

**Commits:**
- `44944ef` — initial CRUD implementation
- `3df9224` — fix: use JSONResponse instead of HTTPException for D-15 raw error format

**Verification:** 6/6 CRUD API tests pass, 82/82 non-API tests pass (no regression).

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] HTTPException wraps detail in {"detail": ...} breaking D-15 format**
- **Found during:** Task 2 test run
- **Issue:** FastAPI's `HTTPException` with a dict `detail` returns `{"detail": {"error": {...}}}` not `{"error": {...}}` as D-15 requires
- **Fix:** Replaced all error returns with a `_error_response()` helper using `JSONResponse` directly, which bypasses the `detail` wrapper
- **Files modified:** `eeagentforge/eeagentforge/api/routers/agents.py`
- **Commit:** `3df9224`

**2. [Rule 1 - Bug] Test used `runtime.definition` but AgentRuntime stores as `runtime._definition`**
- **Found during:** Task 1 verification of `build_from_definition()`
- **Issue:** `AgentRuntime.__init__` stores definition as `self._definition` (private). Test asserted `runtime.definition.agent_id` which raised `AttributeError`
- **Fix:** Updated test assertion to use `runtime._definition.agent_id`
- **Files modified:** `eeagentforge/tests/factory/test_factory.py`
- **Commit:** `3df9224`

## Known Stubs

- `POST /agents/{agent_id}/chat` returns 501 "Not implemented — see Plan 03" — intentional, implemented in Plan 03

## Decisions Made

1. **JSONResponse over HTTPException for D-15 errors** — FastAPI's `HTTPException` automatically wraps the `detail` payload in `{"detail": ...}`, which conflicts with D-15 requiring `{"error": {...}}` at root level. Solution: use `JSONResponse(status_code=N, content={...})` directly for all error responses.

2. **`registry._agents` direct access for POST /agents** — The `AgentRegistry.register()` method takes a file path. Since the definition is already parsed from the YAML string, we write directly to `registry._agents` to avoid re-serializing to disk and re-reading. This is a controlled internal access within the same module boundary.

## Self-Check

Files created/modified:
- [x] `eeagentforge/eeagentforge/config/models.py` — contains `from_yaml_string`
- [x] `eeagentforge/eeagentforge/factory/factory.py` — contains `build_from_definition`
- [x] `eeagentforge/eeagentforge/api/routers/agents.py` — contains all 5 route handlers
- [x] `eeagentforge/tests/config/test_models.py` — 4 new from_yaml_string tests
- [x] `eeagentforge/tests/factory/test_factory.py` — 2 new build_from_definition tests

Commits:
- [x] `cdfbacd` — test(06-02): RED tests
- [x] `e1b2229` — feat(06-02): helper methods
- [x] `44944ef` — feat(06-02): CRUD routes
- [x] `3df9224` — fix(06-02): JSONResponse error format

## Self-Check: PASSED
