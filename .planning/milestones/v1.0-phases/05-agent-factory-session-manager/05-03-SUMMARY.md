---
phase: "05"
plan: "03"
subsystem: factory
tags: [factory, registry, checkpointer, AgentFactory, AgentRegistry, SQLite, session-management]
dependency_graph:
  requires:
    - "05-02"  # AgentRuntime.arun() 3-tuple contract + checkpointer param
    - "05-01"  # tests/factory/ RED tests created
  provides:
    - "eeagentforge.factory.AgentFactory.build()"
    - "eeagentforge.factory.AgentRegistry"
    - "eeagentforge.factory.registry singleton"
    - "eeagentforge.factory.get_checkpointer()"
  affects:
    - "05-04"  # session integration tests that use factory
    - "06-*"   # Phase 6 FastAPI will call AgentFactory.build() and registry.list_all()
tech_stack:
  added:
    - "eeagentforge/factory/ package (4 files)"
  patterns:
    - "Module-level singleton (mirrors tools/__init__.py)"
    - "Lazy import pattern for circular dependency avoidance"
    - "Optional test injection for llm and checkpointer params"
    - "Lazy global singleton for AsyncSqliteSaver (D-13)"
key_files:
  created:
    - "eeagentforge/eeagentforge/factory/__init__.py"
    - "eeagentforge/eeagentforge/factory/factory.py"
    - "eeagentforge/eeagentforge/factory/agent_registry.py"
    - "eeagentforge/eeagentforge/factory/checkpointer.py"
  modified: []
decisions:
  - "AgentFactory.build() static method — no instantiation required (D-04)"
  - "AgentFactory.build() propagates FileNotFoundError/ValueError from from_yaml() — never returns None (D-03)"
  - "AgentRegistry.scan_dir() skips invalid YAML silently to stderr — partial directory loading"
  - "get_checkpointer() lazy singleton held open for process lifetime (D-13) — avoids context-manager close pitfall"
  - "factory/__init__.py pattern mirrors eeagentforge/tools/__init__.py exactly for API consistency"
metrics:
  duration_seconds: 135
  completed_date: "2026-04-02"
  tasks_completed: 2
  tasks_planned: 2
  files_created: 4
  files_modified: 0
---

# Phase 05 Plan 03: Factory Module Summary

AgentFactory static build(), AgentRegistry singleton with scan_dir/register/get/unregister, and lazy AsyncSqliteSaver get_checkpointer() — wiring the factory layer that Phase 6 FastAPI will call directly.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Create factory/checkpointer.py | a0d04d9 | eeagentforge/factory/checkpointer.py |
| 2 | Create factory.py, agent_registry.py, factory/__init__.py | 5d085ad | eeagentforge/factory/__init__.py, factory.py, agent_registry.py |

## What Was Built

### factory/checkpointer.py

Lazy global singleton for `AsyncSqliteSaver`. Key design:
- Module-level `_saver` and `_conn` globals — only initialized on first `get_checkpointer()` call
- `CHECKPOINTS_DB_PATH` env var overrides default `.checkpoints/agents.db`
- `Path.mkdir(parents=True, exist_ok=True)` auto-creates the directory
- `await saver.setup()` called once to create WAL-mode SQLite tables
- Tests entirely bypass this via `MemorySaver()` injected to `AgentFactory.build(checkpointer=...)`

### factory/factory.py — AgentFactory

Pure static factory. Two lazy imports (AgentDefinition, AgentRuntime) prevent circular imports:
```python
AgentFactory.build("agents/echo_agent.yaml", llm=stub, checkpointer=MemorySaver())
```
Raises `FileNotFoundError` or `ValueError` on bad YAML — never returns `None` (D-03).

### factory/agent_registry.py — AgentRegistry

Full D-08 interface: `register()`, `scan_dir()`, `get()`, `list_all()`, `unregister()`.
`scan_dir()` uses `glob.glob` + sorted paths; invalid YAML files are skipped with a stderr warning.
`get()` raises `KeyError` with a human-readable message for unknown `agent_id`.
Module-level `registry = AgentRegistry()` singleton exported for production use.

### factory/__init__.py

Public API surface: `AgentFactory`, `AgentRegistry`, `registry`, `get_checkpointer`.
Pattern exactly mirrors `eeagentforge/tools/__init__.py` for API consistency.

## Verification Evidence

```
tests/factory/test_factory.py::test_build_echo_agent PASSED
tests/factory/test_factory.py::test_build_missing_yaml PASSED
tests/factory/test_factory.py::test_build_invalid_schema PASSED
tests/factory/test_factory.py::test_arun_returns_three_tuple PASSED
tests/factory/test_registry.py::test_register_and_get PASSED
tests/factory/test_registry.py::test_register_returns_definition PASSED
tests/factory/test_registry.py::test_list_all_returns_all_registered PASSED
tests/factory/test_registry.py::test_unregister_removes_agent PASSED
tests/factory/test_registry.py::test_get_unknown_raises_key_error PASSED
tests/factory/test_registry.py::test_scan_dir_registers_all_yaml PASSED
tests/factory/test_session.py::test_session_continuation PASSED
tests/factory/test_session.py::test_new_session_is_isolated PASSED
tests/factory/test_session.py::test_arun_returns_three_tuple_shape PASSED

13 passed in 0.15s — full suite 76 passed, 0 failures
```

## Deviations from Plan

None — plan executed exactly as written. All files created with the exact content specified in the plan. No auto-fixes were needed.

## Known Stubs

None — all factory methods are fully wired. `get_checkpointer()` production path is fully implemented (not a stub). The `scan_dir()` stderr warning for invalid YAML is intentional partial-loading behavior, not a stub.

## Self-Check: PASSED
