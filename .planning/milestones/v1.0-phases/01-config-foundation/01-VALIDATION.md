---
phase: 1
slug: config-foundation
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-04-01
---

# Phase 1 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest ^8.x |
| **Config file** | `pyproject.toml` `[tool.pytest.ini_options]` — created in Wave 0 |
| **Quick run command** | `uv run pytest tests/config/ -x -q` |
| **Full suite command** | `uv run pytest tests/ -v` |
| **Estimated runtime** | ~5 seconds |

---

## Sampling Rate

- **After every task commit:** Run `uv run pytest tests/config/ -x -q`
- **After every plan wave:** Run `uv run pytest tests/ -v`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 5 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 1-01-01 | 01 | 0 | CONFIG-01 | unit | `uv run pytest tests/config/test_loader.py::test_minimal_yaml_loads -x` | ❌ W0 | ⬜ pending |
| 1-01-02 | 01 | 0 | CONFIG-01 | unit | `uv run pytest tests/config/test_loader.py::test_full_yaml_loads -x` | ❌ W0 | ⬜ pending |
| 1-01-03 | 01 | 0 | CONFIG-02 | unit | `uv run pytest tests/config/test_errors.py::test_invalid_provider_prefix -x` | ❌ W0 | ⬜ pending |
| 1-01-04 | 01 | 0 | CONFIG-02 | unit | `uv run pytest tests/config/test_models.py::test_extra_field_rejected -x` | ❌ W0 | ⬜ pending |
| 1-01-05 | 01 | 0 | CONFIG-02 | unit | `uv run pytest tests/config/test_errors.py::test_multiple_errors_collected -x` | ❌ W0 | ⬜ pending |
| 1-01-06 | 01 | 0 | CONFIG-02 | unit | `uv run pytest tests/config/test_loader.py::test_empty_yaml_error -x` | ❌ W0 | ⬜ pending |
| 1-01-07 | 01 | 0 | CONFIG-03 | unit | `uv run pytest tests/config/test_models.py::test_json_schema_generated -x` | ❌ W0 | ⬜ pending |
| 1-01-08 | 01 | 0 | CONFIG-04 | unit | `uv run pytest tests/config/test_models.py::test_all_providers_accepted -x` | ❌ W0 | ⬜ pending |
| 1-01-09 | 01 | 0 | CONFIG-04 | unit | `uv run pytest tests/config/test_models.py::test_unknown_provider_rejected -x` | ❌ W0 | ⬜ pending |
| 1-01-10 | 01 | 0 | CONFIG-05 | unit | `uv run pytest tests/config/test_models.py::test_tools_list_stored -x` | ❌ W0 | ⬜ pending |
| 1-01-11 | 01 | 0 | CONFIG-05 | unit | `uv run pytest tests/config/test_models.py::test_tools_default_empty -x` | ❌ W0 | ⬜ pending |
| 1-01-12 | 01 | 0 | CONFIG-06 | unit | `uv run pytest tests/config/test_models.py::test_memory_strategy_values -x` | ❌ W0 | ⬜ pending |
| 1-01-13 | 01 | 0 | CONFIG-06 | unit | `uv run pytest tests/config/test_models.py::test_memory_strategy_invalid -x` | ❌ W0 | ⬜ pending |
| 1-01-14 | 01 | 0 | CONFIG-06 | unit | `uv run pytest tests/config/test_models.py::test_memory_defaults -x` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `pyproject.toml` — project config + pytest config + uv project init
- [ ] `eeagentforge/__init__.py` — package root
- [ ] `eeagentforge/config/__init__.py` — config subpackage
- [ ] `tests/__init__.py` — test package
- [ ] `tests/config/__init__.py` — config test subpackage
- [ ] `tests/conftest.py` — shared fixtures (tmp_path YAML files)
- [ ] `tests/config/test_models.py` — AgentDefinition + MemoryConfig unit tests (stubs)
- [ ] `tests/config/test_loader.py` — from_yaml() and load tests (stubs)
- [ ] `tests/config/test_errors.py` — format_validation_errors() tests (stubs)
- [ ] Framework install: `uv add --dev pytest pytest-asyncio mypy ruff`

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| SCHEMA.md documents every field with type, default, and example | CONFIG-03 | Requires human review of documentation quality | Open `docs/SCHEMA.md`, verify each field has: name, type, default value, inline example |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 5s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
