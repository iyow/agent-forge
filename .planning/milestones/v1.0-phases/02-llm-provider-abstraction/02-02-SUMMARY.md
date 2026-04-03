---
phase: 02-llm-provider-abstraction
plan: 02
subsystem: llm-provider
tags: [langchain-anthropic, langchain-openai, langchain-core, BaseChatModel, provider-factory, pydantic-v2]

# Dependency graph
requires:
  - phase: 01-config-foundation
    provides: AgentDefinition Pydantic v2 model — extended here with 3 endpoint fields
  - phase: 02-01
    provides: RED state provider stubs + test file (Wave 0 infrastructure)
provides:
  - get_llm(AgentDefinition) -> BaseChatModel provider factory
  - AnthropicProvider: ChatAnthropic with prefix-stripping, base_url/api_key_env/headers forwarding
  - OpenAIProvider: ChatOpenAI with prefix-stripping, base_url/api_key_env/headers forwarding
  - BaseLLMProvider ABC (for future provider additions)
  - AgentDefinition.base_url / api_key_env / headers optional endpoint fields
  - PROVIDERS registry dict (extend by adding one entry + one module)
affects: [03-agent-runtime, 04-memory-integration, 05-agent-factory]

# Tech tracking
tech-stack:
  added:
    - langchain-anthropic 1.4.0 (ChatAnthropic, 1.x current stable)
    - langchain-openai 1.1.12 (ChatOpenAI, 1.x current stable)
    - langchain-core 1.x (BaseChatModel, ChatResult, ChatGeneration, AIMessage)
  patterns:
    - Provider ABC with abstract build(definition) -> BaseChatModel
    - Registry dict (PROVIDERS) for provider routing — no if/elif chains
    - model.split("/", 1) prefix extraction at both routing and construction layers
    - os.environ.get(api_key_env) with explicit None-check + ValueError for fail-fast key resolution
    - patch.object(ProviderClass, "_generate", fake_fn) for CI mocking (preserves isinstance semantics)
    - conftest.py dummy API key fixtures for CI provider construction

key-files:
  created:
    - eeagentforge/eeagentforge/providers/base.py (BaseLLMProvider ABC)
    - eeagentforge/eeagentforge/providers/anthropic.py (AnthropicProvider)
    - eeagentforge/eeagentforge/providers/openai.py (OpenAIProvider)
    - eeagentforge/eeagentforge/providers/registry.py (PROVIDERS + get_llm())
    - eeagentforge/tests/providers/conftest.py (dummy API key fixtures for CI)
  modified:
    - eeagentforge/eeagentforge/config/models.py (added base_url, api_key_env, headers fields)
    - eeagentforge/eeagentforge/providers/__init__.py (exports: get_llm, BaseLLMProvider, PROVIDERS)

key-decisions:
  - "providers/__init__.py exports get_llm, BaseLLMProvider, PROVIDERS as public API surface"
  - "tests/providers/conftest.py sets dummy OPENAI_API_KEY and ANTHROPIC_API_KEY to allow ChatOpenAI/ChatAnthropic construction without real keys in CI"
  - "ChatOpenAI 1.1.12 validates OPENAI_API_KEY at construction time (not call time) — conftest dummy key is the correct CI pattern"
  - "No @override decorator used (avoids typing_extensions import overhead for simple overrides)"

patterns-established:
  - "Provider prefix stripping: model_id = definition.model.split('/\", 1)[1] — always first line of build()"
  - "Registry routing: provider_key = definition.model.split('/\", 1)[0]; PROVIDERS.get(provider_key)"
  - "api_key_env guard: if definition.api_key_env is not None: api_key = os.environ.get(...); if not api_key: raise ValueError"
  - "CI test conftest: set dummy env vars for provider construction so tests run without real API keys"

requirements-completed: [LLM-01, LLM-02, LLM-03, LLM-04]

# Metrics
duration: 5min
completed: 2026-04-01
---

# Phase 2 Plan 02: LLM Provider Abstraction (GREEN) Summary

**Provider factory layer: get_llm(AgentDefinition) routes anthropic/ and openai/ prefixes to ChatAnthropic and ChatOpenAI via registry dict with zero provider-specific logic outside providers/ module**

## Performance

- **Duration:** 5 min
- **Started:** 2026-04-01T12:07:29Z
- **Completed:** 2026-04-01T12:12:03Z
- **Tasks:** 2
- **Files modified:** 7 (1 modified + 5 created + 1 created for CI)

## Accomplishments

- `AgentDefinition` extended with `base_url`, `api_key_env`, `headers` optional fields (backward-compatible, 17 Phase 1 tests still pass)
- `get_llm(definition)` factory routes `provider/model_id` strings to registered `BaseChatModel` provider instances via `PROVIDERS` dict
- `AnthropicProvider` and `OpenAIProvider` each strip their prefix, forward all 3 endpoint fields, and raise human-readable `ValueError` when `api_key_env` references a missing env var
- Swap invariant proven: same `AgentDefinition` (minus `model:` field) passes both Anthropic and OpenAI providers — LLM-02 and LLM-03 requirements met
- 29 tests pass (17 Phase 1 + 12 Phase 2), 0 failed

## Task Commits

Each task was committed atomically:

1. **Task 1: Back-patch AgentDefinition with endpoint fields** - `586a6e6` (feat)
2. **Task 2: Implement provider classes and get_llm() registry** - `5d0118b` (feat)

## Files Created/Modified

- `eeagentforge/eeagentforge/config/models.py` - Added `base_url`, `api_key_env`, `headers` optional fields to `AgentDefinition`
- `eeagentforge/eeagentforge/providers/base.py` - `BaseLLMProvider` ABC with abstract `build(definition) -> BaseChatModel`
- `eeagentforge/eeagentforge/providers/anthropic.py` - `AnthropicProvider.build()` returning `ChatAnthropic` with prefix stripping and endpoint forwarding
- `eeagentforge/eeagentforge/providers/openai.py` - `OpenAIProvider.build()` returning `ChatOpenAI` with prefix stripping and endpoint forwarding
- `eeagentforge/eeagentforge/providers/registry.py` - `PROVIDERS` dict + `get_llm()` factory with `ValueError` on unknown prefix
- `eeagentforge/eeagentforge/providers/__init__.py` - Public API exports: `get_llm`, `BaseLLMProvider`, `PROVIDERS`
- `eeagentforge/tests/providers/conftest.py` - Dummy API key fixtures (`autouse=True`) for CI provider construction without real keys

## Decisions Made

- Used `conftest.py` dummy API key fixtures rather than passing placeholder keys in provider code, keeping production `OpenAIProvider` clean and not assuming a default key value
- No `@override` decorator used (Python 3.12+ typing feature) to maintain 3.11 compatibility
- Registry uses `sorted(PROVIDERS.keys())` in error message for deterministic output

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] ChatOpenAI 1.1.12 requires OPENAI_API_KEY at construction time**
- **Found during:** Task 2 (implement provider classes and get_llm() registry)
- **Issue:** Research document stated "Construction succeeds even with no OPENAI_API_KEY set (default is None) — API validation at call time". This was incorrect for langchain-openai 1.1.12. The `validate_environment` method creates `AsyncOpenAI(api_key=None)` which raises `openai.OpenAIError` at construction, not call time. 4 tests failed (all OpenAI tests).
- **Fix:** Created `tests/providers/conftest.py` with an `autouse=True` fixture that sets `OPENAI_API_KEY=sk-fake-for-testing` (and `ANTHROPIC_API_KEY`) when not already set. This matches the pattern used by OpenAI-compatible APIs (LM Studio, etc.) and the langchain-openai docs' own examples.
- **Files modified:** `eeagentforge/tests/providers/conftest.py` (created)
- **Verification:** All 29 tests pass after fixture addition
- **Committed in:** `5d0118b` (Task 2 commit)

---

**Total deviations:** 1 auto-fixed (Rule 1 - Bug: research document had incorrect claim about ChatOpenAI construction-time API key validation)
**Impact on plan:** Fix was necessary for test correctness. Conftest approach is the correct CI pattern — no changes to production provider code.

## Issues Encountered

- `langchain-openai` 1.1.12 validates `OPENAI_API_KEY` at object construction time (not inference time), contrary to the research document's claim. The `AsyncOpenAI` client initialization in `validate_environment()` raises immediately when no key is found. Fixed via CI test conftest rather than provider code change — keeping providers clean.

## User Setup Required

None — no external service configuration required. Tests use patched `_generate` with dummy API keys. Real API keys (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`) are needed for actual agent invocation in Phase 3+.

## Next Phase Readiness

- `get_llm(AgentDefinition)` is the Phase 3 entry point — returns a `BaseChatModel` ready for `.invoke()`, `.stream()`, `.ainvoke()`
- `AgentDefinition` is fully extended with endpoint fields — Phase 4 memory config fields can be read alongside
- No LangGraph imports in `providers/` module — strict boundary enforced for Phase 3 graph integration
- To add a new provider (Google, Ollama): add 1 line to `PROVIDERS` dict + create a new module file

## Self-Check: PASSED

- All 7 created/modified files confirmed present on disk
- Commits 586a6e6 (Task 1) and 5d0118b (Task 2) confirmed in git log
- 29 tests pass (final run: `uv run pytest tests/ -q`)
- No langgraph imports in providers/ confirmed
- SUMMARY.md present at .planning/phases/02-llm-provider-abstraction/02-02-SUMMARY.md

---
*Phase: 02-llm-provider-abstraction*
*Completed: 2026-04-01*
