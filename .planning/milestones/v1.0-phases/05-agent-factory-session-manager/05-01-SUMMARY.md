---
phase: 05-agent-factory-session-manager
plan: "01"
subsystem: test-scaffolding
tags: [tdd, red-state, factory, session, registry, arun]
dependency_graph:
  requires: []
  provides:
    - "RED test state for Plans 02 and 03 to make GREEN"
    - "AgentFactory.build() API contract locked in tests"
    - "AgentRegistry interface contract locked in tests"
    - "arun() 3-tuple contract locked in test_agent.py"
  affects:
    - "eeagentforge/tests/runtime/test_agent.py"
    - "eeagentforge/tests/factory/"
tech_stack:
  added: []
  patterns:
    - "TDD RED state: write failing tests before any implementation exists"
    - "3-tuple unpack pattern: answer, logs, session_id = await runtime.arun(...)"
    - "fresh_registry fixture per test to avoid singleton state bleed"
key_files:
  created:
    - eeagentforge/tests/factory/__init__.py
    - eeagentforge/tests/factory/test_factory.py
    - eeagentforge/tests/factory/test_registry.py
    - eeagentforge/tests/factory/test_session.py
  modified:
    - eeagentforge/tests/runtime/test_agent.py
decisions:
  - "tests/factory/ layout mirrors tests/runtime/ pattern for consistency"
  - "fresh_registry fixture for AgentRegistry tests — prevents singleton state bleed (D-08 Pitfall 4)"
  - "dummy_api_keys autouse fixture in test_factory.py and test_session.py — OPENAI/ANTHROPIC keys needed for MemorySaver construction even when llm is injected"
  - "bad_yaml_path fixture uses tmp_path (missing 'model' field) — triggers ValueError via AgentDefinition.from_yaml()"
metrics:
  duration_seconds: 166
  completed_date: "2026-04-02T12:15:22Z"
  tasks_completed: 2
  tasks_total: 2
  files_created: 4
  files_modified: 1
---

# Phase 05 Plan 01: TDD RED Scaffolding — Factory + Session Contracts Summary

**One-liner:** Locked 3-tuple arun() and AgentFactory/AgentRegistry API contracts in failing tests (RED state) before any factory implementation exists.

## What Was Built

Wave 0 TDD scaffolding — all tests written to fail intentionally. No production code was changed in this plan.

### Task 1: Updated tests/runtime/test_agent.py (3-tuple RED)

Updated all 4 existing arun() tests to unpack `(answer, logs, session_id)` instead of `(answer, logs)`. Added 2 new tests:

- `test_arun_auto_generates_session_id` — verifies D-05: fresh UUID per call when no session_id given
- `test_arun_accepts_session_id_param` — verifies D-05/D-07: echoes back the provided session_id

**RED confirmation:** `ValueError: not enough values to unpack (expected 3, got 2)` — arun() still returns 2-tuple.

### Task 2: Created tests/factory/ package (4 files)

- `tests/factory/__init__.py` — package marker for pytest collection
- `tests/factory/test_factory.py` — 4 tests covering `AgentFactory.build()` (CONFIG-01, CONFIG-02, RUNTIME-01)
- `tests/factory/test_registry.py` — 6 tests covering `AgentRegistry` (D-08 interface: register, get, list_all, unregister, scan_dir, unknown key error)
- `tests/factory/test_session.py` — 3 tests covering session_id continuity (D-05, D-06, D-07, D-12)

**RED confirmation:** `ModuleNotFoundError: No module named 'eeagentforge.factory'` — factory module does not exist until Plans 02+03.

## Verification Results

| Check | Command | Result |
|-------|---------|--------|
| test_agent.py RED | pytest tests/runtime/test_agent.py -x -q | FAILED — "not enough values to unpack" |
| tests/factory/ RED | pytest tests/factory/ -x -q | ERROR — ModuleNotFoundError |
| Import path present | grep "from eeagentforge.factory import AgentFactory" | Found at line 9 |
| 3-tuple unpack count | grep "answer, logs, session_id" test_agent.py | 4 occurrences |
| New tests added | grep test_arun_auto/accepts | 1 each |

## Deviations from Plan

None — plan executed exactly as written.

## Known Stubs

None — this plan creates test stubs intentionally (RED state). The stub nature is by design:
- `tests/factory/test_factory.py` imports `from eeagentforge.factory import AgentFactory` which does not exist
- `tests/factory/test_registry.py` imports `from eeagentforge.factory.agent_registry import AgentRegistry` which does not exist
- `tests/runtime/test_agent.py` expects `arun()` to return 3-tuple but it currently returns 2-tuple

These are intentional RED states. Plans 02 and 03 will make them GREEN.

## Commits

| Task | Commit | Description |
|------|--------|-------------|
| Task 1 | 5b15359 | test(05-01): update test_agent.py to expect 3-tuple from arun() |
| Task 2 | 41ce1ed | test(05-01): create tests/factory/ package with RED test stubs |

## Self-Check: PASSED
