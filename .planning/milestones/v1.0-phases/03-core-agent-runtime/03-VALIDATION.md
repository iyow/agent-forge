---
phase: 3
slug: core-agent-runtime
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-04-02
---

# Phase 3 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 7.x (async via pytest-asyncio) |
| **Config file** | `pyproject.toml` — `[tool.pytest.ini_options]` |
| **Quick run command** | `uv run pytest tests/runtime/ tests/tools/ -x -q` |
| **Full suite command** | `uv run pytest tests/ -q --tb=short` |
| **Estimated runtime** | ~15 seconds |

---

## Sampling Rate

- **After every task commit:** Run `uv run pytest tests/runtime/ tests/tools/ -x -q`
- **After every plan wave:** Run `uv run pytest tests/ -q --tb=short`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 15 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 3-01-01 | 01 | 1 | TOOLS-01, TOOLS-03 | unit | `uv run pytest tests/tools/test_registry.py -x -q` | ❌ W0 | ⬜ pending |
| 3-01-02 | 01 | 1 | TOOLS-02 | unit | `uv run pytest tests/tools/test_builtin.py -x -q` | ❌ W0 | ⬜ pending |
| 3-01-03 | 01 | 1 | RUNTIME-03 | unit | `uv run pytest tests/tools/test_tool_error.py -x -q` | ❌ W0 | ⬜ pending |
| 3-02-01 | 02 | 2 | RUNTIME-01, RUNTIME-02, RUNTIME-03 | integration | `uv run pytest tests/runtime/test_agent.py -x -q` | ❌ W0 | ⬜ pending |
| 3-02-02 | 02 | 2 | RUNTIME-05 | unit | `uv run pytest tests/runtime/test_step_log.py -x -q` | ❌ W0 | ⬜ pending |
| 3-02-03 | 02 | 2 | RUNTIME-01 | unit | `uv run pytest tests/runtime/test_nodes.py -x -q` | ❌ W0 | ⬜ pending |
| 3-03-01 | 03 | 3 | RUNTIME-01, RUNTIME-02, RUNTIME-03 | integration | `uv run pytest tests/runtime/test_agent.py tests/runtime/test_nodes.py -x -q` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `tests/runtime/__init__.py` — runtime test package init
- [ ] `tests/runtime/conftest.py` — shared fixtures: stub_llm, make_definition, dummy_api_keys
- [ ] `tests/runtime/test_step_log.py` — stubs for RUNTIME-05
- [ ] `tests/runtime/test_agent_state.py` — AgentState shape test stubs
- [ ] `tests/runtime/test_nodes.py` — stubs for RUNTIME-01, RUNTIME-02, RUNTIME-03 (node isolation)
- [ ] `tests/runtime/test_agent.py` — stubs for RUNTIME-01, RUNTIME-02, RUNTIME-03 (end-to-end)
- [ ] `tests/tools/__init__.py` — tools test package init
- [ ] `tests/tools/conftest.py` — fresh_registry fixture
- [ ] `tests/tools/test_registry.py` — stubs for TOOLS-01, TOOLS-03
- [ ] `tests/tools/test_builtin.py` — stubs for TOOLS-02 (echo, calculator)
- [ ] `tests/tools/test_tool_error.py` — stubs for RUNTIME-03 (tool error isolation)
- [ ] `pytest-asyncio>=0.23` — async test support if not already installed

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Token count accuracy in StepLog | RUNTIME-05 | Depends on live LLM response; mocks return 0 | Run `asyncio.run(agent.arun([HumanMessage(...)]))` and verify `logs[0].token_count > 0` |
| LLM-driven multi-step reasoning quality | RUNTIME-01 | LLM output is non-deterministic | Run research_agent example with `echo` tool; verify it calls tool at least once before answering |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 15s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
