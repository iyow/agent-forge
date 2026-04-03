---
phase: 6
slug: fastapi-api-streaming
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-04-02
---

# Phase 6 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 9.0.2 + pytest-asyncio 1.3.0 |
| **Config file** | `eeagentforge/pyproject.toml` (`[tool.pytest.ini_options]`, `asyncio_mode = "auto"`) |
| **Quick run command** | `cd eeagentforge && uv run pytest tests/api/ -x -q` |
| **Full suite command** | `cd eeagentforge && uv run pytest tests/ -q` |
| **Estimated runtime** | ~15 seconds |

---

## Sampling Rate

- **After every task commit:** Run `cd eeagentforge && uv run pytest tests/api/ -x -q`
- **After every plan wave:** Run `cd eeagentforge && uv run pytest tests/ -q`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 15 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 6-01-01 | 01 | 0 | API-01..05 | unit/integration | `uv run pytest tests/api/ -x -q` | ❌ Wave 0 | ⬜ pending |
| 6-02-01 | 02 | 1 | API-02 | integration | `uv run pytest tests/api/test_agents.py::test_list_agents -x` | ❌ Wave 0 | ⬜ pending |
| 6-02-02 | 02 | 1 | API-03 | integration | `uv run pytest tests/api/test_agents.py::test_register_agent -x` | ❌ Wave 0 | ⬜ pending |
| 6-02-03 | 02 | 1 | API-05 | smoke | `uv run pytest tests/api/test_agents.py::test_docs_available -x` | ❌ Wave 0 | ⬜ pending |
| 6-03-01 | 03 | 2 | API-01 | integration | `uv run pytest tests/api/test_agents.py::test_chat_returns_response -x` | ❌ Wave 0 | ⬜ pending |
| 6-03-02 | 03 | 2 | API-04 | integration | `uv run pytest tests/api/test_agents.py::test_chat_sse_streams -x` | ❌ Wave 0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `eeagentforge/tests/api/__init__.py` — marks test package
- [ ] `eeagentforge/tests/api/conftest.py` — `app` fixture (lifespan override), `async_client` fixture, `stub_runtime` fixture (mocks `AgentRuntime.astream()`)
- [ ] `eeagentforge/tests/api/test_agents.py` — all 5 API endpoint tests in RED state (API-01 through API-05)
- [ ] `eeagentforge/eeagentforge/api/__init__.py` — marks API package
- [ ] `eeagentforge/eeagentforge/api/schemas.py` — Pydantic request/response models stub
- [ ] `eeagentforge/eeagentforge/api/routers/__init__.py` — marks routers package
- [ ] `eeagentforge/eeagentforge/api/routers/agents.py` — route stubs (returning 501 Not Implemented)
- [ ] `eeagentforge/eeagentforge/api/main.py` — FastAPI app skeleton with lifespan and middleware
- [ ] `eeagentforge/eeagentforge/api/settings.py` — pydantic-settings `Settings` class stub

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| SSE stream visible in `curl --no-buffer` | API-04 | Cannot fully simulate real curl network behavior in pytest | Run: `uvicorn eeagentforge.api.main:app --reload`, then `curl -N --no-buffer -X POST http://localhost:8000/agents/{agent_id}/chat -H "Content-Type: application/json" -d '{"message":"hello"}'` and verify SSE events appear line-by-line in real time |
| `/docs` renders OpenAPI UI in browser | API-05 | Browser rendering is not covered by pytest | Navigate to `http://localhost:8000/docs` and verify the Swagger UI loads with all 6 endpoints listed |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 15s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
