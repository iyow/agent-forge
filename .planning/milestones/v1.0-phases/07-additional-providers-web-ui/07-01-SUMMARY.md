---
phase: 07-additional-providers-web-ui
plan: "01"
subsystem: llm-providers
tags: [langchain-google-genai, langchain-ollama, gemini, ollama, provider-registry, tdd]

# Dependency graph
requires:
  - phase: 02-llm-provider-abstraction
    provides: BaseLLMProvider ABC, registry.py PROVIDERS dict, AnthropicProvider + OpenAIProvider reference pattern

provides:
  - GeminiProvider class (eeagentforge/providers/gemini.py) — ChatGoogleGenerativeAI via langchain-google-genai 4.x
  - OllamaProvider class (eeagentforge/providers/ollama.py) — ChatOllama via langchain-ollama 1.x
  - 4-provider PROVIDERS registry dict (anthropic, openai, google, ollama)
  - Swap invariant test coverage for all 4 providers

affects:
  - 07-additional-providers-web-ui (plans 02-05)
  - Any future plan that uses model: google/... or model: ollama/... in YAML configs

# Tech tracking
tech-stack:
  added:
    - langchain-google-genai>=4.2.1 (unified google-genai SDK, 4.x not 2.x)
    - langchain-ollama>=1.0.1 (LangChain-native Ollama integration)
    - google-genai==1.70.0 (peer dep for langchain-google-genai 4.x)
  patterns:
    - lazy import inside build() method avoids top-level import errors when provider not used
    - provider prefix routing: one PROVIDERS dict entry + one module = full provider support
    - no api_key for local services (Ollama) — distinguish from cloud providers in conftest

key-files:
  created:
    - eeagentforge/eeagentforge/providers/gemini.py
    - eeagentforge/eeagentforge/providers/ollama.py
  modified:
    - eeagentforge/eeagentforge/providers/registry.py
    - eeagentforge/pyproject.toml
    - eeagentforge/uv.lock
    - eeagentforge/tests/providers/test_providers.py
    - eeagentforge/tests/providers/conftest.py

key-decisions:
  - "langchain-google-genai 4.x (not 2.x) — uses unified google-genai SDK; api_key kwarg replaces google_api_key"
  - "ChatGoogleGenerativeAI 4.x has no base_url param — silently log warning and ignore when set"
  - "Ollama requires no API key — local daemon service, do not add OLLAMA_API_KEY to conftest"
  - "langchain-ollama 1.0.1 installed (NOT the raw ollama PyPI package which has no BaseChatModel)"
  - "GOOGLE_API_KEY added to conftest dummy_api_keys autouse fixture for CI compatibility"

patterns-established:
  - "GeminiProvider: lazy import + model_id strip + optional api_key_env — mirrors AnthropicProvider exactly minus base_url/headers"
  - "OllamaProvider: lazy import + model_id strip + optional base_url — no API key"
  - "swap_invariant test extended to 4 providers — all use same AgentDefinition shape, only model: prefix differs"

requirements-completed:
  - LLM-01

# Metrics
duration: 19min
completed: 2026-04-03
---

# Phase 7 Plan 01: Additional Providers Summary

**GeminiProvider (langchain-google-genai 4.x) and OllamaProvider (langchain-ollama 1.x) added to the pluggable registry — developers can now specify `model: google/gemini-2.0-flash` or `model: ollama/llama3` in YAML with zero code changes**

## Performance

- **Duration:** 19 min
- **Started:** 2026-04-03T06:54:18Z
- **Completed:** 2026-04-03T07:13:32Z
- **Tasks:** 2 (TDD RED + GREEN)
- **Files modified:** 7

## Accomplishments

- Created GeminiProvider using langchain-google-genai 4.x unified SDK with api_key_env support
- Created OllamaProvider using langchain-ollama 1.x with base_url forwarding, no API key required
- Updated registry.py PROVIDERS dict with "google" and "ollama" entries (2 lines total)
- Extended test_swap_invariant to cover all 4 providers — proves swappability contract holds
- All 18 provider tests pass, full suite regression-free

## Task Commits

Each task was committed atomically:

1. **Task 1: RED — extend test_providers.py with failing Gemini + Ollama tests** - `57d646d` (test)
2. **Task 2: GREEN — implement GeminiProvider + OllamaProvider + install packages** - `22b4ae1` (feat)

_Note: TDD plan — RED commit followed by GREEN commit as per protocol._

## Files Created/Modified

- `eeagentforge/eeagentforge/providers/gemini.py` - GeminiProvider class, builds ChatGoogleGenerativeAI from AgentDefinition
- `eeagentforge/eeagentforge/providers/ollama.py` - OllamaProvider class, builds ChatOllama from AgentDefinition
- `eeagentforge/eeagentforge/providers/registry.py` - Added GeminiProvider + OllamaProvider imports and PROVIDERS entries
- `eeagentforge/pyproject.toml` - Added langchain-google-genai>=4.2.1 and langchain-ollama>=1.0.1
- `eeagentforge/uv.lock` - Updated with new package hashes
- `eeagentforge/tests/providers/test_providers.py` - Added 4 new tests + extended swap_invariant parametrize
- `eeagentforge/tests/providers/conftest.py` - Added GOOGLE_API_KEY dummy key fixture

## Decisions Made

- **langchain-google-genai 4.x not 2.x**: The plan specifies `>=4.2.1` explicitly because 4.x uses the unified google-genai SDK. The stack doc referenced 2.1.12 but the plan overrides this — 4.2.1 is correct.
- **ChatGoogleGenerativeAI has no base_url**: 4.x dropped custom endpoint support for standard API. OllamaProvider correctly supports base_url for remote Ollama daemons.
- **Lazy imports inside build()**: Pattern established in Phase 2 maintained — providers not imported at module load time, only when actually used.

## Deviations from Plan

None — plan executed exactly as written. The package versions (`langchain-google-genai>=4.2.1`, `langchain-ollama>=1.0.1`) were installed as specified. All test expectations matched implementation.

## Issues Encountered

None.

## User Setup Required

For Gemini provider: set `GOOGLE_API_KEY` environment variable (or use `api_key_env` in YAML to name a custom env var).
For Ollama provider: no API key required — ensure Ollama daemon is running at `localhost:11434` (or specify `base_url` in YAML).

No external service configuration required for tests (conftest.py provides dummy keys).

## Next Phase Readiness

- All 4 LLM providers (anthropic, openai, google, ollama) are registered and tested
- Registry is fully extensible — adding provider 5+ requires 1 new module + 1 PROVIDERS line
- Plans 02-05 can use any of the 4 providers in YAML fixtures
- LLM-01 requirement fully satisfied

---
*Phase: 07-additional-providers-web-ui*
*Completed: 2026-04-03*

## Self-Check: PASSED

- FOUND: eeagentforge/eeagentforge/providers/gemini.py
- FOUND: eeagentforge/eeagentforge/providers/ollama.py
- FOUND: .planning/phases/07-additional-providers-web-ui/07-01-SUMMARY.md
- FOUND commit: 57d646d (test RED)
- FOUND commit: 22b4ae1 (feat GREEN)
