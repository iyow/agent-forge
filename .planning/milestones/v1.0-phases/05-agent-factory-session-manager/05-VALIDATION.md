---
phase: 5
slug: agent-factory-session-manager
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-04-02
---

# Phase 5 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 8.x + pytest-asyncio |
| **Config file** | `eeagentforge/pyproject.toml` `[tool.pytest.ini_options]` |
| **Quick run command** | `cd eeagentforge && .venv/bin/python3 -m pytest tests/factory/ -x -q` |
| **Full suite command** | `cd eeagentforge && .venv/bin/python3 -m pytest tests/ -x -q` |
| **Estimated runtime** | ~15 seconds |

---

## Sampling Rate

- **After every task commit:** Run `cd eeagentforge && .venv/bin/python3 -m pytest tests/ -x -q`
- **After every plan wave:** Run `cd eeagentforge && .venv/bin/python3 -m pytest tests/ -q`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 15 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 05-01-01 | 01 | 0 | RUNTIME (compat) | unit | `pytest tests/runtime/test_agent.py -x -q` | ✅ | ⬜ pending |
| 05-01-02 | 01 | 0 | CONFIG-01 stub | unit | `pytest tests/factory/ -x -q` | ❌ W0 | ⬜ pending |
| 05-01-03 | 01 | 1 | internal | unit | `pytest tests/factory/test_factory.py -x -q` | ❌ W0 | ⬜ pending |
| 05-01-04 | 01 | 1 | internal | unit | `pytest tests/runtime/test_agent.py -x -q` | ✅ | ⬜ pending |
| 05-02-01 | 02 | 1 | CONFIG-01, CONFIG-02 | integration | `pytest tests/factory/test_factory.py -x -q` | ❌ W0 | ⬜ pending |
| 05-02-02 | 02 | 1 | D-05/D-06/D-07 | integration | `pytest tests/factory/test_session.py -x -q` | ❌ W0 | ⬜ pending |
| 05-03-01 | 03 | 2 | D-08 | unit | `pytest tests/factory/test_registry.py -x -q` | ❌ W0 | ⬜ pending |
| 05-04-01 | 04 | 2 | RUNTIME-01 | integration | `pytest tests/factory/test_factory.py::test_arun_returns_three_tuple -x -q` | ❌ W0 | ⬜ pending |
| regression | all | final | all 61+ | regression | `pytest tests/ -q` | ✅ | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `tests/factory/__init__.py` — package file for new test directory
- [ ] `tests/factory/test_factory.py` — stubs for CONFIG-01, CONFIG-02, RUNTIME-01 (factory path)
- [ ] `tests/factory/test_registry.py` — stubs for D-08 (AgentRegistry full interface)
- [ ] `tests/factory/test_session.py` — stubs for D-05/D-06/D-07 (session_id continuity)
- [ ] Update `tests/runtime/test_agent.py` — unpack 3-tuple in all 4 existing arun() tests

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| SQLite `.checkpoints/agents.db` file persists between process restarts | D-11 | Requires killing and restarting Python process | `python -c "from eeagentforge.factory.checkpointer import get_checkpointer; ..."` then restart and verify |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 15s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
