# Phase 2: LLM Provider Abstraction - Context

**Gathered:** 2026-04-01
**Status:** Ready for planning

<domain>
## Phase Boundary

Build the LLM provider abstraction layer. A developer writes `model: anthropic/claude-opus-4-6` in YAML — Phase 2 parses the provider prefix, instantiates the correct `langchain-*` `BaseChatModel`, and returns it. Changing the `model:` field switches provider with zero code changes (the "swap invariant").

**In scope:** Provider factory (`get_llm()`), per-provider builder classes, custom endpoint config (`base_url`, `api_key_env`, `headers`), back-patch `AgentDefinition` with endpoint fields, CI mock tests for Anthropic + OpenAI.
**Out of scope:** LangGraph graph execution, AgentState definition, tool calling, memory integration, Google/Ollama providers (Phase 3+).

</domain>

<decisions>
## Implementation Decisions

### Provider Scope
- **D-01:** Phase 2 implements **Anthropic + OpenAI only**. Google and Ollama are deferred to later phases.
- **D-02:** Both providers support **configurable custom endpoints** — company-internal proxies, self-hosted instances, or OpenAI-compatible endpoints.
- **D-03:** Custom endpoint fields are **top-level in `AgentDefinition`** (not nested under `model:` block): `base_url`, `api_key_env`, `headers`.
- **D-04:** All three endpoint fields are **Optional with `None` defaults**. When `None`, each provider uses its default behavior (official endpoint, default env var key, no custom headers).
- **D-05:** `headers` field type is `dict[str, str] | None`. Example use: `X-Corp-Tenant`, `X-Request-Source`.

YAML example (company proxy):
```yaml
model: openai/gpt-4o
base_url: https://company.internal/v1
api_key_env: COMPANY_OPENAI_KEY
headers:
  X-Corp-Tenant: team-a
  X-Request-Source: eeagentforge
```

YAML example (default, no custom endpoint):
```yaml
model: anthropic/claude-opus-4-6
```

### AgentDefinition Back-patch (Phase 1 Extension)
- **D-06:** Phase 2 adds `base_url: str | None = None`, `api_key_env: str | None = None`, `headers: dict[str, str] | None = None` to `AgentDefinition` in `eeagentforge/config/models.py`. This is a backward-compatible addition — existing YAMLs without these fields continue to work.
- **D-07:** `VALID_PREFIXES` and all Phase 1 validation rules remain unchanged. Phase 2 only adds fields.

### Abstraction Depth — Module Structure
- **D-08:** Use **class hierarchy** (not a simple function + dict):
  - `eeagentforge/providers/base.py` — `BaseLLMProvider(ABC)` with abstract `build(definition: AgentDefinition) -> BaseChatModel`
  - `eeagentforge/providers/anthropic.py` — `AnthropicProvider(BaseLLMProvider)`
  - `eeagentforge/providers/openai.py` — `OpenAIProvider(BaseLLMProvider)`
  - `eeagentforge/providers/registry.py` — `PROVIDERS: dict[str, BaseLLMProvider]` + `get_llm(definition: AgentDefinition) -> BaseChatModel`
- **D-09:** `get_llm()` is the single public entry point. It reads `definition.model`, splits on `/` to get the provider key, looks up the registry, and calls `provider.build(definition)`.
- **D-10:** Provider classes handle `base_url`, `api_key_env`, `headers` from the definition. Unknown provider prefix raises `ValueError` with a human-readable message.

### CI Testing Strategy
- **D-11:** CI uses **mock/stub approach** — no real API calls, no API keys needed in CI.
- **D-12:** Stub `BaseChatModel` by subclassing and overriding `_generate()` (or via `MagicMock` / `unittest.mock.patch`). The stub returns a deterministic `AIMessage`.
- **D-13:** Tests verify: (1) `get_llm()` returns a `BaseChatModel` instance for both providers; (2) `.invoke()` returns `AIMessage` for both providers; (3) custom `base_url`/`api_key_env`/`headers` are passed through to the provider constructor; (4) unknown provider prefix raises `ValueError`.
- **D-14:** The CI test exercises the **same `AgentDefinition`** against ≥2 providers (Anthropic and OpenAI), both must pass — this directly validates the swap invariant.

### LangGraph Integration Depth
- **D-15:** Phase 2 does **not** build a LangGraph node or `StateGraph`. Integration stops at `.invoke()`.
- **D-16:** Rationale: `AgentState` definition and graph topology belong to Phase 3 (Agent Runtime). `langchain-*` provider packages implement `BaseChatModel`, which is LangGraph-compatible by design — no additional proof needed in Phase 2.
- **D-17:** Phase 3 will build the LangGraph graph on top of the `get_llm()` factory. No Phase 2 API changes should be needed at that point.

### Claude's Discretion
- How to pass `headers` to each provider's underlying HTTP client (Anthropic SDK `default_headers`, OpenAI SDK `default_headers`).
- Whether to use `os.environ.get(api_key_env)` or `os.environ[api_key_env]` (raise vs. None on missing key).
- Whether `AnthropicProvider` and `OpenAIProvider` are stateless (no `__init__` args) or take constructor config.
- Test file layout: one `test_providers.py` or split per-provider.

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Phase 1 Contract (Input to Phase 2)
- `.planning/phases/01-config-foundation/01-CONTEXT.md` — All Phase 1 decisions; `AgentDefinition` structure, `VALID_PREFIXES`, validation rules
- `eeagentforge/eeagentforge/config/models.py` — Current `AgentDefinition` implementation; Phase 2 adds fields here

### Requirements
- `.planning/REQUIREMENTS.md` §PROVIDER-01–05 (or equivalent LLM abstraction section) — Phase 2 acceptance criteria

### Technology Stack
- `.planning/research/STACK.md` §LLM Provider Layer — `langchain-anthropic ^0.3.22`, `langchain-openai ^0.3.35`; use `BaseChatModel` for type hints
- `.planning/research/STACK.md` §What NOT to Use — `langchain.llms.*` deprecated, use `langchain_core.language_models.chat_models.BaseChatModel`; `openai` SDK directly in LangGraph nodes is forbidden
- `.planning/research/STACK.md` §Core Orchestration — LangGraph 1.x API surface (for Phase 3 compatibility awareness)

### Architecture
- `.planning/research/ARCHITECTURE.md` — `providers/` module layout; `LLMResolver`/factory pattern; `BaseChatModel` abstraction boundary

### Pitfalls
- `.planning/research/PITFALLS.md` — Provider leakage anti-pattern (no `if provider == "anthropic"` outside `providers/` module)

### Roadmap
- `.planning/ROADMAP.md` §Phase 2 — 4 success criteria defining "done" for this phase

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `eeagentforge/eeagentforge/config/models.py` — `AgentDefinition`, `MemoryConfig`, `VALID_PREFIXES`; Phase 2 imports `AgentDefinition` as the input type for `get_llm()` and extends it with endpoint fields
- Phase 1 YAML parsing and validation infrastructure — already handles `from_yaml()`, all Phase 2 needs to do is add 3 optional fields

### Established Patterns
- Pydantic v2 `BaseModel` with `ConfigDict(extra='forbid')` — continue this pattern for any new models
- `VALID_PREFIXES` tuple in `models.py` — Phase 2 uses the same prefix to route to the correct provider class
- `yaml.safe_load()` always — do not change

### Integration Points
- `get_llm(definition: AgentDefinition) -> BaseChatModel` is consumed by Phase 3 (Agent Runtime — LangGraph node calls this to get the LLM)
- `AgentDefinition` (extended with endpoint fields) is consumed by Phase 4 (memory layer reads `memory.*`)
- Provider classes must NOT import or reference LangGraph — they only return `BaseChatModel`

</code_context>

<deferred>
## Deferred Ideas

- **Google (Gemini) provider** — `langchain-google-genai ^2.1.12`; deferred to Phase 3 or later
- **Ollama provider** — `langchain-ollama`; deferred, use `langchain-ollama` NOT `ollama` PyPI package when implemented
- **LangGraph single-node test** — considered but deferred to Phase 3 where `AgentState` is defined
- **Production session store (Redis)** — not needed until Phase 6+ multi-user scope
- **`api_key` inline in YAML** — discussed but rejected; always use env var reference (`api_key_env`) to avoid secret leakage

</deferred>

---

*Phase: 02-llm-provider-abstraction*
*Context gathered: 2026-04-01*
