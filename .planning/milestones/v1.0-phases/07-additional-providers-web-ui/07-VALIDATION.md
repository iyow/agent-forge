---
phase: 7
slug: additional-providers-web-ui
status: draft
nyquist_compliant: true
wave_0_complete: true
created: 2026-04-03
---

# Phase 7 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest (backend only — frontend has no test requirement per 07-RESEARCH.md) |
| **Config file** | `eeagentforge/pyproject.toml` |
| **Quick run command** | `cd eeagentforge && uv run pytest tests/ -x -q` |
| **Full suite command** | `cd eeagentforge && uv run pytest tests/ -v` |
| **Estimated runtime** | ~30 seconds |

> Note: 07-RESEARCH.md explicitly exempts the React frontend from automated test requirements
> ("vitest setup is deferred — not required for v1 Web UI"). No vitest/frontend test commands
> are included in this validation contract.

---

## Sampling Rate

- **After every task commit:** Run `cd eeagentforge && uv run pytest tests/ -x -q`
- **After every plan wave:** Run `cd eeagentforge && uv run pytest tests/ -v`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 30 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | Status |
|---------|------|------|-------------|-----------|-------------------|--------|
| 07-01-T1 | 01 | 1 | LLM-01 | unit RED | `cd eeagentforge && uv run pytest tests/providers/test_providers.py --co -q` | ⬜ pending |
| 07-01-T2 | 01 | 1 | LLM-01 | unit GREEN | `cd eeagentforge && uv run pytest tests/providers/test_providers.py -x -q` | ⬜ pending |
| 07-02-T1 | 02 | 1 | UI-05,UI-06 | unit RED | `cd eeagentforge && uv run pytest tests/api/test_sessions.py tests/api/test_memories.py --co -q` | ⬜ pending |
| 07-02-T2 | 02 | 1 | UI-05,UI-06 | unit GREEN | `cd eeagentforge && uv run pytest tests/api/test_sessions.py tests/api/test_memories.py -v --tb=short` | ⬜ pending |
| 07-03-T1 | 03 | 2 | UI-01 | build | `cd eeagentforge/frontend && test -f components.json && ls src/components/ui/button.tsx && npm run build` | ⬜ pending |
| 07-03-T2 | 03 | 2 | UI-01,UI-02,UI-03 | build | `cd eeagentforge/frontend && npm run build` | ⬜ pending |
| 07-04-T1 | 04 | 3 | UI-04,UI-05,UI-06 | build | `cd eeagentforge/frontend && npm run build` | ⬜ pending |
| 07-04-T2 | 04 | 3 | UI-04,UI-05,UI-06 | e2e | `cd eeagentforge && uv run pytest tests/ -q && cd frontend && npm run build` | ⬜ pending |
| 07-05-T1 | 05 | 4 | UI-07,DEPLOY-01 | integration | `cd eeagentforge && uv run uvicorn eeagentforge.api.main:app --port 8999 &` | ⬜ pending |
| 07-05-T2 | 05 | 4 | DEPLOY-01 | checkpoint | human-verify (browser visual) | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave Structure

| Wave | Plans | Dependency |
|------|-------|------------|
| 1 | 07-01, 07-02 | independent (no deps) — run in parallel |
| 2 | 07-03 | depends_on: 07-02 (needs sessions/memories API for proxy target) |
| 3 | 07-04 | depends_on: 07-02 (HistoryTab/MemoryTab call sessions+memories endpoints), 07-03 (needs React scaffold) |
| 4 | 07-05 | depends_on: 07-01, 07-02, 07-03, 07-04 (final integration + human verify) |

---

## Nyquist Compliance

All tasks have `<automated>` verify commands in their `<verify>` blocks, or are
`checkpoint:human-verify` tasks with documented manual instructions. No three consecutive
tasks lack automated verification.

Backend pytest tests cover:
- Plan 01: Provider unit tests (Gemini + Ollama factory methods)
- Plan 02: Sessions + memories API endpoint tests (TDD RED→GREEN)

Frontend build verification (`npm run build`) serves as the automated gate for Plans 03-04.
Plan 03 Task 1 also includes intermediate checks for `components.json` (shadcn init) and
`src/components/ui/button.tsx` (shadcn add) before the final build gate.
Full integration is verified manually via checkpoint in Plan 05.

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Gemini streaming in real browser | UI-03 | Requires live Gemini API key + browser | Open `/chat`, send message, verify tokens stream in real time |
| Ollama live model inference | LLM-01 | Requires running Ollama daemon + pulled model | `ollama run llama3`, configure agent, test via API |
| React SSE streaming renders correctly | UI-03 | Visual verification of incremental text rendering | Observe chat UI during streaming response |
| Full Web UI flow end-to-end | UI-01 through UI-07 | Browser visual + interaction | Plan 05 checkpoint: agent list, chat, history, memory tabs |

---

## Validation Sign-Off

- [x] All tasks have `<automated>` verify or `checkpoint:human-verify` with manual instructions
- [x] Sampling continuity: no 3 consecutive tasks without automated verify
- [x] No Watch-mode flags in any verify command
- [x] Feedback latency < 30s (pytest suite ~30s)
- [x] Frontend path is `frontend/` throughout (not `web/`)
- [x] No vitest frontend test requirements (deferred per 07-RESEARCH.md)
- [x] `nyquist_compliant: true` set in frontmatter
- [x] Test paths use `tests/providers/test_providers.py` (not `tests/test_providers.py`)
- [x] Wave structure matches plan frontmatter: Wave 1 (07-01+07-02), Wave 2 (07-03), Wave 3 (07-04), Wave 4 (07-05)

**Approval:** pending
