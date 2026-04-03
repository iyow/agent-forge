---
phase: 2
slug: llm-provider-abstraction
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-04-01
---

# Phase 2 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 8.x (already in pyproject.toml dev dependencies) |
| **Config file** | `eeagentforge/pyproject.toml` — `[tool.pytest.ini_options]` |
| **Quick run command** | `cd eeagentforge && uv run pytest tests/providers/ -q` |
| **Full suite command** | `cd eeagentforge && uv run pytest tests/ -q` |
| **Estimated runtime** | ~3 seconds (all mocked, no API calls) |

---

## Sampling Rate

- **After every task commit:** Run `cd eeagentforge && uv run pytest tests/providers/ -q`
- **After every plan wave:** Run `cd eeagentforge && uv run pytest tests/ -q` (includes Phase 1 regression)
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** ~3 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 2-01-01 | 01 | 0 | LLM-01, LLM-02, LLM-03, LLM-04 | unit | `cd eeagentforge && uv run pytest tests/providers/ -q` | ❌ W0 | ⬜ pending |
| 2-02-01 | 02 | 1 | D-06 | regression | `cd eeagentforge && uv run pytest tests/config/ -q` | ✅ | ⬜ pending |
| 2-02-02 | 02 | 1 | LLM-01 | unit | `pytest tests/providers/test_providers.py::test_anthropic_returns_basechatmodel -x` | ❌ W0 | ⬜ pending |
| 2-02-03 | 02 | 1 | LLM-01 | unit | `pytest tests/providers/test_providers.py::test_openai_returns_basechatmodel -x` | ❌ W0 | ⬜ pending |
| 2-02-04 | 02 | 1 | LLM-02, LLM-03 | unit | `pytest tests/providers/test_providers.py::test_swap_invariant -x` | ❌ W0 | ⬜ pending |
| 2-02-05 | 02 | 1 | LLM-04 | unit | `pytest tests/providers/test_providers.py::test_invoke_returns_aimessage -x` | ❌ W0 | ⬜ pending |
| 2-02-06 | 02 | 1 | D-13 | unit | `pytest tests/providers/test_providers.py::test_custom_base_url_passed_through -x` | ❌ W0 | ⬜ pending |
| 2-02-07 | 02 | 1 | D-13 | unit | `pytest tests/providers/test_providers.py::test_custom_api_key_env -x` | ❌ W0 | ⬜ pending |
| 2-02-08 | 02 | 1 | D-13 | unit | `pytest tests/providers/test_providers.py::test_custom_headers_passed_through -x` | ❌ W0 | ⬜ pending |
| 2-02-09 | 02 | 1 | D-10 | unit | `pytest tests/providers/test_providers.py::test_unknown_provider_raises -x` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `tests/providers/__init__.py` — empty init for pytest discovery
- [ ] `tests/providers/test_providers.py` — all Phase 2 test stubs (RED state): `test_anthropic_returns_basechatmodel`, `test_openai_returns_basechatmodel`, `test_swap_invariant`, `test_invoke_returns_aimessage`, `test_custom_base_url_passed_through`, `test_custom_api_key_env`, `test_custom_headers_passed_through`, `test_unknown_provider_raises`, `test_agentdefinition_defaults`
- [ ] `eeagentforge/providers/__init__.py` — empty init (stub)
- [ ] `eeagentforge/providers/base.py` — stub `BaseLLMProvider(ABC)` with `pass`
- [ ] `eeagentforge/providers/anthropic.py` — stub `AnthropicProvider` with `pass`
- [ ] `eeagentforge/providers/openai.py` — stub `OpenAIProvider` with `pass`
- [ ] `eeagentforge/providers/registry.py` — stub `PROVIDERS` dict and `get_llm()` with `raise NotImplementedError`
- [ ] Package install: `cd eeagentforge && uv add "langchain-anthropic>=1.4.0" "langchain-openai>=1.1.12"`

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| ChatAnthropic construction with real ANTHROPIC_API_KEY | LLM-01 | Requires real API key; CI uses mock | Set ANTHROPIC_API_KEY and run `python -c "from eeagentforge.providers.registry import get_llm; from eeagentforge.config.models import AgentDefinition; llm = get_llm(AgentDefinition(model='anthropic/claude-opus-4-6')); print(llm)"` |
| ChatOpenAI construction with real OPENAI_API_KEY | LLM-01 | Requires real API key; CI uses mock | Same as above with `openai/gpt-4o` |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 5s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
