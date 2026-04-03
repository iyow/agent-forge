---
phase: 4
slug: memory-integration
status: draft
nyquist_compliant: true
wave_0_complete: true
created: 2026-04-02
---

# Phase 4 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 7.x |
| **Config file** | eeagentforge/pyproject.toml (tool.pytest.ini_options) |
| **Quick run command** | `cd eeagentforge && uv run pytest tests/memory/ -q` |
| **Full suite command** | `cd eeagentforge && uv run pytest tests/ -q` |
| **Estimated runtime** | ~15 seconds |

---

## Sampling Rate

- **After every task commit:** Run `cd eeagentforge && uv run pytest tests/memory/ -q`
- **After every plan wave:** Run `cd eeagentforge && uv run pytest tests/ -q`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 15 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 4-W0-01 | 04-01 | 0 | MEMORY-02 | unit | `uv run pytest tests/memory/test_memory_search.py::test_persistent_recall -q` | ✅ W0 | ⬜ pending |
| 4-W0-02 | 04-01 | 0 | MEMORY-05 | unit | `uv run pytest tests/memory/test_memory_none.py::test_none_strategy_no_mem0_calls -q` | ✅ W0 | ⬜ pending |
| 4-W0-03 | 04-01 | 0 | MEMORY-04 | unit | `uv run pytest tests/memory/test_memory_isolation.py::test_agents_isolated -q` | ✅ W0 | ⬜ pending |
| 4-W0-04 | 04-01 | 0 | MEMORY-03 | unit | `uv run pytest tests/memory/test_memory_search.py::test_top_k_limit -q` | ✅ W0 | ⬜ pending |
| 4-W0-05 | 04-01 | 0 | RUNTIME-04 | unit | `uv run pytest tests/runtime/test_structured_output.py -q` | ✅ W0 | ⬜ pending |
| 4-02-01 | 04-02 | 1 | MEMORY-02,03 | unit | `uv run pytest tests/memory/test_memory_search.py -q` | ✅ | ⬜ pending |
| 4-03-01 | 04-03 | 2 | MEMORY-02,03,04,05 | unit | `uv run pytest tests/memory/ -q` | ✅ | ⬜ pending |
| 4-04-01 | 04-04 | 3 | RUNTIME-04 | unit | `uv run pytest tests/runtime/test_structured_output.py -q` | ✅ | ⬜ pending |
| 4-05-01 | 04-05 | 4 | ALL | full | `uv run pytest tests/ -q` | ✅ | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [x] `eeagentforge/tests/memory/__init__.py` — package marker
- [x] `eeagentforge/tests/memory/conftest.py` — `mock_memory` fixture + `make_persistent_definition` helper
- [x] `eeagentforge/tests/memory/test_memory_search.py` — RED stubs for MEMORY-02, MEMORY-03
- [x] `eeagentforge/tests/memory/test_memory_isolation.py` — RED stub for MEMORY-04
- [x] `eeagentforge/tests/memory/test_memory_none.py` — RED stubs for MEMORY-05
- [x] `eeagentforge/tests/runtime/test_structured_output.py` — RED stubs for RUNTIME-04

*Wave 0 complete: all test files exist with real assertions; fail with ImportError until 04-02 creates the memory module.*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Memory persists across process restarts | MEMORY-02 | Requires real qdrant storage write + process kill + restart | Start agent, state a fact, exit, restart, ask agent to recall the fact |
| Two parallel agents don't share memories in live session | MEMORY-04 | Parallel process coordination | Start agent-A and agent-B simultaneously, state different facts to each, verify neither recalls the other's fact |

---

## Validation Sign-Off

- [x] All tasks have `<automated>` verify or Wave 0 dependencies
- [x] Sampling continuity: no 3 consecutive tasks without automated verify
- [x] Wave 0 covers all MISSING references
- [x] No watch-mode flags
- [x] Feedback latency < 15s
- [x] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
