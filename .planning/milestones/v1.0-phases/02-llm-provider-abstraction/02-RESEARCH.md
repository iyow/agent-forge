# Phase 2: LLM Provider Abstraction - Research

**Researched:** 2026-04-01
**Domain:** langchain-anthropic / langchain-openai provider factory, BaseChatModel abstraction, Pydantic v2 field extension
**Confidence:** HIGH

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

- **D-01:** Phase 2 implements Anthropic + OpenAI only. Google and Ollama deferred.
- **D-02:** Both providers support configurable custom endpoints (base_url, api_key_env, headers).
- **D-03:** Custom endpoint fields are top-level in AgentDefinition, not nested under model:.
- **D-04:** All three endpoint fields are Optional with None defaults.
- **D-05:** headers field type is dict[str, str] | None.
- **D-06:** Back-patch AgentDefinition with base_url, api_key_env, headers (all Optional[str|None]).
- **D-07:** VALID_PREFIXES and all Phase 1 validation rules remain unchanged.
- **D-08:** Class hierarchy: BaseLLMProvider(ABC) -> AnthropicProvider / OpenAIProvider. Registry dict in registry.py.
- **D-09:** get_llm() is the single public entry point. Splits model on '/', looks up registry, calls provider.build(definition).
- **D-10:** Provider classes handle endpoint fields. Unknown prefix raises ValueError with human-readable message.
- **D-11:** CI uses mock/stub approach — no real API calls, no API keys needed in CI.
- **D-12:** Stub BaseChatModel by subclassing and overriding _generate() (preferred) or via MagicMock/patch.
- **D-13:** Tests verify: (1) get_llm() returns BaseChatModel instance for both providers; (2) .invoke() returns AIMessage; (3) custom endpoint fields passed through to provider constructor; (4) unknown provider raises ValueError.
- **D-14:** Same AgentDefinition exercises ≥2 providers (Anthropic and OpenAI), both must pass.
- **D-15:** Phase 2 does not build a LangGraph node or StateGraph. Integration stops at .invoke().
- **D-16:** BaseChatModel is LangGraph-compatible by design — no additional proof needed in Phase 2.
- **D-17:** Phase 3 will build LangGraph graph on top of get_llm(). No Phase 2 API changes needed.

### Claude's Discretion

- How to pass headers to each provider's underlying HTTP client.
- Whether to use os.environ.get(api_key_env) or os.environ[api_key_env] (raise vs None on missing key).
- Whether AnthropicProvider and OpenAIProvider are stateless (no __init__ args) or take constructor config.
- Test file layout: one test_providers.py or split per-provider.

### Deferred Ideas (OUT OF SCOPE)

- Google (Gemini) provider — langchain-google-genai ^2.1.12; deferred to Phase 3 or later.
- Ollama provider — langchain-ollama; deferred.
- LangGraph single-node test — deferred to Phase 3 where AgentState is defined.
- Production session store (Redis) — not needed until Phase 6+.
- api_key inline in YAML — rejected; always use env var reference (api_key_env) to avoid secret leakage.
</user_constraints>

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| LLM-01 | System supports Claude (Anthropic), OpenAI GPT, Ollama local models as inference backends | AnthropicProvider + OpenAIProvider cover Anthropic and OpenAI. Ollama deferred per D-01. |
| LLM-02 | Switching LLM Provider requires only changing the YAML model field, no code changes | get_llm(definition) reads definition.model, routes via PROVIDERS dict — no code changes for provider switch. |
| LLM-03 | Provider compatibility test — same AgentDefinition runs on ≥2 providers and passes | D-14 mandates this. test_swap_invariant() exercises same AgentDefinition against both providers. |
| LLM-04 | Tool call format differences between providers handled by framework internally, invisible to agent code | BaseChatModel contract normalizes tool_use (Anthropic) and function_calling (OpenAI) to ToolCall objects — handled by langchain-* provider packages, zero code in get_llm(). |
</phase_requirements>

---

## Summary

Phase 2 builds a provider factory layer on top of the Phase 1 `AgentDefinition` contract. The factory reads a `provider/model_id` string, routes to the correct `langchain-*` class, and returns a `BaseChatModel` — the single abstraction that LangGraph, Phase 3, and tests can all consume without knowing which provider is active. This is the "swap invariant": changing `model: anthropic/claude-opus-4-6` to `model: openai/gpt-4o` in YAML is the only change required.

The two provider packages — `langchain-anthropic` (now at 1.4.0, not 0.3.22 from STACK.md) and `langchain-openai` (now at 1.1.12, not 0.3.35) — have both graduated to 1.x series. The constructor APIs for both packages are confirmed from direct wheel inspection. Both support `base_url`, `api_key` (reads from env var by default), and `default_headers` as direct constructor parameters. No httpx client manipulation is needed — native fields handle all Phase 2 use cases.

The CI mock strategy is confirmed: subclass `BaseChatModel` and override `_generate()` to return a deterministic `AIMessage`. This is exactly the pattern used by `langchain_core.language_models.fake_chat_models.FakeListChatModel`. `MagicMock` alone is insufficient because `isinstance(mock, BaseChatModel)` returns False, which would break D-13 test assertion (1).

**Primary recommendation:** Use `langchain-anthropic ^1.4.0` and `langchain-openai ^1.1.12`. Both provider classes are stateless (no `__init__` args). Use `os.environ.get(api_key_env)` with explicit None-check that raises `ValueError` for fail-fast behavior. Use a single `tests/providers/test_providers.py` file.

---

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| langchain-anthropic | ^1.4.0 | ChatAnthropic class, Anthropic API integration | 1.x is the current stable series. 0.3.x is legacy. Native BaseChatModel, streaming, tool_use. |
| langchain-openai | ^1.1.12 | ChatOpenAI class, OpenAI API integration | 1.x current stable. Native BaseChatModel, function_calling, JSON mode. |
| langchain-core | ^1.2.23 | BaseChatModel, ChatResult, ChatGeneration, AIMessage, fake_chat_models | Mandatory shared runtime for all langchain-* packages. Import types from here. |

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| pytest-mock | ^3.15.1 | mocker fixture for unittest.mock.patch | Use for patching _generate on real ChatAnthropic/ChatOpenAI instances in CI tests. Optional — subclass approach is preferred. |

**Version alert:** STACK.md listed `langchain-anthropic ^0.3.22` and `langchain-openai ^0.3.35`. Both are legacy 0.x versions. The 1.x series is the current stable release for both packages. The 0.3.x versions still exist on PyPI but should not be used for new development.

**Version verification (confirmed from PyPI JSON API, 2026-04-01):**

| Package | STACK.md listed | Actual current | Series note |
|---------|----------------|----------------|-------------|
| langchain-anthropic | 0.3.22 | **1.4.0** | 0.3.x is legacy; 1.x is current stable |
| langchain-openai | 0.3.35 | **1.1.12** | 0.3.x is legacy; 1.x is current stable |
| langchain-core | 0.3.83 | **1.2.23** | Same pattern — 1.x is current |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| subclass BaseChatModel for mock | MagicMock alone | MagicMock fails isinstance(mock, BaseChatModel) — breaks D-13 assertion (1). Subclass is required. |
| subclass BaseChatModel for mock | unittest.mock.patch("_generate") on real class | Patch approach works and avoids installing anthropic SDK in CI, but requires care to patch at the right module path. Both approaches are valid. |
| registry dict | if/elif chain | if/elif requires modifying registry logic to add providers; dict is a 1-line addition. |
| os.environ.get + None check | os.environ[key] | KeyError from os.environ is not user-friendly. getenv + explicit ValueError gives a human-readable message with the env var name. |

**Installation (add to pyproject.toml):**

```toml
[project]
dependencies = [
    "pydantic>=2.12.5",
    "pyyaml>=6.0.3",
    "langchain-anthropic>=1.4.0",
    "langchain-openai>=1.1.12",
]
```

```bash
cd eeagentforge && uv add "langchain-anthropic>=1.4.0" "langchain-openai>=1.1.12"
```

---

## Architecture Patterns

### Recommended Project Structure

```
eeagentforge/
├── config/
│   ├── models.py          # EXISTING — add base_url, api_key_env, headers fields here
│   ├── loader.py          # EXISTING — unchanged
│   ├── errors.py          # EXISTING — unchanged
│   └── __init__.py        # EXISTING — update exports
├── providers/
│   ├── __init__.py        # Export: get_llm, BaseLLMProvider
│   ├── base.py            # BaseLLMProvider(ABC) with abstract build()
│   ├── anthropic.py       # AnthropicProvider(BaseLLMProvider)
│   ├── openai.py          # OpenAIProvider(BaseLLMProvider)
│   └── registry.py        # PROVIDERS dict + get_llm() function
tests/
├── config/                # EXISTING Phase 1 tests (17 pass, do not break)
└── providers/
    ├── __init__.py
    └── test_providers.py  # All Phase 2 tests
```

### Pattern 1: Abstract Provider Base

**What:** ABC with a single abstract `build()` method. Stateless — no constructor args.

**When to use:** Every new provider inherits from this.

```python
# Source: CONTEXT.md D-08; langchain-core BaseChatModel contract
# eeagentforge/providers/base.py
from __future__ import annotations
from abc import ABC, abstractmethod
from langchain_core.language_models.chat_models import BaseChatModel
from eeagentforge.config.models import AgentDefinition


class BaseLLMProvider(ABC):
    """Abstract base for all LLM provider builders.

    Stateless — no __init__ args. Instantiate once, reuse for any AgentDefinition.
    """

    @abstractmethod
    def build(self, definition: AgentDefinition) -> BaseChatModel:
        """Construct and return a BaseChatModel from an AgentDefinition.

        Args:
            definition: Validated agent config. Provider reads model, base_url,
                        api_key_env, and headers from this object.

        Returns:
            A BaseChatModel instance ready for .invoke(), .stream(), .ainvoke().

        Raises:
            ValueError: If api_key_env is set but the referenced env var is missing.
        """
        ...
```

### Pattern 2: AnthropicProvider — Confirmed Constructor API

**What:** Instantiates `ChatAnthropic` from `langchain-anthropic 1.4.0` using verified constructor params.

**Key confirmed facts (from wheel source inspection):**
- `model` param accepts the model name WITHOUT provider prefix (e.g. `"claude-opus-4-6"`, not `"anthropic/claude-opus-4-6"`)
- `api_key` is the public alias for `anthropic_api_key` — accepts `str | SecretStr`
- `base_url` is the public alias for `anthropic_api_url` — defaults to reading from `ANTHROPIC_API_URL` or `ANTHROPIC_BASE_URL` env vars, then `https://api.anthropic.com`
- `default_headers: Mapping[str, str] | None` — passed directly to every HTTP request
- Construction succeeds even with no `ANTHROPIC_API_KEY` set (default is empty string) — API validation happens at call time, not construction time

```python
# Source: direct inspection of langchain_anthropic/chat_models.py from wheel v1.4.0
# eeagentforge/providers/anthropic.py
from __future__ import annotations
import os
from typing import override
from langchain_anthropic import ChatAnthropic
from langchain_core.language_models.chat_models import BaseChatModel
from eeagentforge.config.models import AgentDefinition
from eeagentforge.providers.base import BaseLLMProvider


class AnthropicProvider(BaseLLMProvider):
    """Builds ChatAnthropic from an AgentDefinition."""

    @override
    def build(self, definition: AgentDefinition) -> BaseChatModel:
        # Strip provider prefix: 'anthropic/claude-opus-4-6' -> 'claude-opus-4-6'
        model_id = definition.model.split("/", 1)[1]

        kwargs: dict = {"model": model_id}

        if definition.base_url is not None:
            kwargs["base_url"] = definition.base_url

        if definition.api_key_env is not None:
            api_key = os.environ.get(definition.api_key_env)
            if not api_key:
                raise ValueError(
                    f"api_key_env={definition.api_key_env!r} is set in agent config "
                    f"but the environment variable is not set or is empty."
                )
            kwargs["api_key"] = api_key

        if definition.headers is not None:
            kwargs["default_headers"] = definition.headers

        return ChatAnthropic(**kwargs)
```

### Pattern 3: OpenAIProvider — Confirmed Constructor API

**Key confirmed facts (from wheel source inspection of langchain-openai 1.1.12):**
- `model` param (alias: `model_name`) — strip provider prefix
- `api_key` is the public alias for `openai_api_key` — reads from `OPENAI_API_KEY` env var by default
- `base_url` is the public alias for `openai_api_base`
- `default_headers: Mapping[str, str] | None` — same field name as ChatAnthropic
- Construction succeeds even with no `OPENAI_API_KEY` set (default is `None`) — API validation at call time

```python
# Source: direct inspection of langchain_openai/chat_models/base.py from wheel v1.1.12
# eeagentforge/providers/openai.py
from __future__ import annotations
import os
from typing import override
from langchain_openai import ChatOpenAI
from langchain_core.language_models.chat_models import BaseChatModel
from eeagentforge.config.models import AgentDefinition
from eeagentforge.providers.base import BaseLLMProvider


class OpenAIProvider(BaseLLMProvider):
    """Builds ChatOpenAI from an AgentDefinition."""

    @override
    def build(self, definition: AgentDefinition) -> BaseChatModel:
        # Strip provider prefix: 'openai/gpt-4o' -> 'gpt-4o'
        model_id = definition.model.split("/", 1)[1]

        kwargs: dict = {"model": model_id}

        if definition.base_url is not None:
            kwargs["base_url"] = definition.base_url

        if definition.api_key_env is not None:
            api_key = os.environ.get(definition.api_key_env)
            if not api_key:
                raise ValueError(
                    f"api_key_env={definition.api_key_env!r} is set in agent config "
                    f"but the environment variable is not set or is empty."
                )
            kwargs["api_key"] = api_key

        if definition.headers is not None:
            kwargs["default_headers"] = definition.headers

        return ChatOpenAI(**kwargs)
```

### Pattern 4: Registry + get_llm()

```python
# Source: CONTEXT.md D-08, D-09
# eeagentforge/providers/registry.py
from __future__ import annotations
from langchain_core.language_models.chat_models import BaseChatModel
from eeagentforge.config.models import AgentDefinition
from eeagentforge.providers.anthropic import AnthropicProvider
from eeagentforge.providers.openai import OpenAIProvider
from eeagentforge.providers.base import BaseLLMProvider

PROVIDERS: dict[str, BaseLLMProvider] = {
    "anthropic": AnthropicProvider(),
    "openai": OpenAIProvider(),
}


def get_llm(definition: AgentDefinition) -> BaseChatModel:
    """Factory: resolve LLM provider from AgentDefinition and return a BaseChatModel.

    Args:
        definition: Validated agent config. Reads definition.model for routing.

    Returns:
        BaseChatModel ready for .invoke(), .stream(), .ainvoke().

    Raises:
        ValueError: If the provider prefix is not registered.
    """
    provider_key = definition.model.split("/", 1)[0]
    provider = PROVIDERS.get(provider_key)
    if provider is None:
        known = ", ".join(PROVIDERS.keys())
        raise ValueError(
            f"Unknown provider prefix {provider_key!r}. "
            f"Registered providers: {known}. "
            f"To add a new provider, register it in eeagentforge/providers/registry.py."
        )
    return provider.build(definition)
```

### Pattern 5: AgentDefinition Back-Patch (Phase 1 Extension)

**What:** Add 3 optional fields to `AgentDefinition` in `models.py`. Backward-compatible.

**Verified behavior (Pydantic 2.12.5):** Adding `Optional[X] = None` fields to a model with `extra="forbid"` is safe — existing YAMLs without these fields parse correctly; extra='forbid' still rejects unknown fields.

```python
# Source: verified with Pydantic 2.12.5 in project venv
# Add to class AgentDefinition in eeagentforge/config/models.py
# After the existing optional fields:

base_url: str | None = None
"""Custom API endpoint URL. When set, overrides the provider's default endpoint.
Use for company-internal proxies, self-hosted instances, or OpenAI-compatible endpoints.
Example: https://company.internal/v1
"""

api_key_env: str | None = None
"""Name of the environment variable holding the API key. When set, the provider reads
os.environ[api_key_env] at construction time and raises ValueError if the var is unset.
When None, each provider falls back to its default env var (ANTHROPIC_API_KEY or OPENAI_API_KEY).
Example: COMPANY_OPENAI_KEY
"""

headers: dict[str, str] | None = None
"""Custom HTTP headers passed to every API request. When None, no extra headers are added.
Example: {"X-Corp-Tenant": "team-a", "X-Request-Source": "eeagentforge"}
"""
```

### Pattern 6: CI Test — Subclass Mock (Preferred)

**What:** Subclass `BaseChatModel`, override `_generate()` to return a deterministic response. No real API call, no env vars needed.

**Why this approach (over MagicMock):** `isinstance(result, BaseChatModel)` returns `True` — required by D-13 assertion (1).

**Reference:** This is exactly the pattern used by `langchain_core.language_models.fake_chat_models.FakeListChatModel` in the official langchain-core package.

```python
# Source: langchain_core/language_models/fake_chat_models.py from langchain-core 1.2.23
# tests/providers/test_providers.py — shared fixture
from __future__ import annotations
from typing import Any
from unittest.mock import patch
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.callbacks import CallbackManagerForLLMRun

from eeagentforge.config.models import AgentDefinition
from eeagentforge.providers.registry import get_llm


# Approach A: patch _generate on the real class (no extra class needed)
def make_anthropic_definition(**overrides: Any) -> AgentDefinition:
    defaults = {"model": "anthropic/claude-opus-4-6"}
    defaults.update(overrides)
    return AgentDefinition(**defaults)


def make_openai_definition(**overrides: Any) -> AgentDefinition:
    defaults = {"model": "openai/gpt-4o"}
    defaults.update(overrides)
    return AgentDefinition(**defaults)


def fake_generate(
    self: Any,
    messages: list[BaseMessage],
    stop: list[str] | None = None,
    run_manager: CallbackManagerForLLMRun | None = None,
    **kwargs: Any,
) -> ChatResult:
    """Deterministic stub: returns AIMessage without HTTP call."""
    return ChatResult(generations=[ChatGeneration(message=AIMessage(content="stub response"))])


# Approach B: subclass (matches FakeMessagesListChatModel pattern)
class StubChatModel(BaseChatModel):
    """In-memory stub for both providers. Returns deterministic AIMessage."""

    @property
    def _llm_type(self) -> str:
        return "stub"

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        return ChatResult(
            generations=[ChatGeneration(message=AIMessage(content="stub"))]
        )
```

### Anti-Patterns to Avoid

- **Provider leakage:** No `if provider == "anthropic"` checks outside the `providers/` module. The whole point of the abstraction is that callers never need to know which provider is active.
- **Passing full model string to provider:** `ChatAnthropic(model="anthropic/claude-opus-4-6")` is WRONG. Always strip the prefix: `model_id = definition.model.split("/", 1)[1]`.
- **Importing `langchain.llms.*`:** Deprecated in 0.3+. These are sync-only text-completion classes. Always use `langchain_core.language_models.chat_models.BaseChatModel`.
- **Importing `openai` SDK directly in provider code:** Bypasses the `BaseChatModel` contract, breaks LangGraph streaming and tool_call tracking. Use `langchain-openai` inside the graph.
- **Using `AgentExecutor` or `LLMChain`:** Legacy patterns. LangGraph is the 2026 replacement.
- **MagicMock for isinstance check:** `MagicMock()` is not a `BaseChatModel` subclass. `isinstance(MagicMock(), BaseChatModel)` is `False`. Use subclass or `unittest.mock.patch("_generate")` on real instances.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| HTTP client with retry logic | Custom httpx retry wrapper | Built into `ChatAnthropic` (max_retries=2 default) and `ChatOpenAI` | Edge cases: exponential backoff, connection pooling, timeout handling |
| Tool call format normalization | Custom tool_use/function_call adapter | langchain-* packages normalize these into `ToolCall` objects on `AIMessage` | Each provider has different JSON schemas; normalization is brittle to change |
| Token counting | Custom tokenizer | langchain-core `get_num_tokens()` on BaseChatModel | tiktoken integration, provider-specific logic |
| Streaming response assembly | Custom chunk accumulator | `BaseChatModel.stream()` / `astream()` | Chunk ordering, partial delta assembly, error mid-stream |
| Secret wrapping | Custom SecretStr | `from pydantic import SecretStr` (already in pydantic 2.x) | Prevents secret logging in tracebacks |

**Key insight:** The langchain-* provider packages solve N×M adapter complexity (N providers × M tool formats). Do not re-solve this.

---

## Common Pitfalls

### Pitfall 1: Full Model String Passed to Provider Constructor

**What goes wrong:** `ChatAnthropic(model="anthropic/claude-opus-4-6")` fails with an Anthropic API error because the API does not recognize model names with a provider prefix.

**Why it happens:** `AgentDefinition.model` stores the full `provider/model_id` string. Developers forget to split.

**How to avoid:** In every `build()` method, always do `model_id = definition.model.split("/", 1)[1]` as the first line before building kwargs.

**Warning signs:** HTTP 400 or "Unknown model" errors from the provider API in integration tests.

---

### Pitfall 2: Version Mismatch — 0.3.x vs 1.x API

**What goes wrong:** STACK.md lists `langchain-anthropic ^0.3.22` and `langchain-openai ^0.3.35`. If the plan installs the 0.3.x series, constructor parameter names may differ from what research found in 1.x.

**Why it happens:** PyPI's local index may return 0.6.x or 0.3.x as "latest" depending on the pip version and index mirror. The 1.x packages are separate entries on PyPI.

**How to avoid:** Pin to 1.x in pyproject.toml: `langchain-anthropic>=1.4.0`. Verify with `uv run python -c "import langchain_anthropic; print(langchain_anthropic.__version__)"` after install. The 1.x API surface (base_url, api_key, default_headers) is confirmed by direct wheel inspection.

**Warning signs:** Import errors on `from langchain_anthropic import ChatAnthropic` if old version installed; different field names at construction time.

---

### Pitfall 3: isinstance Check Fails for MagicMock

**What goes wrong:** D-13 requires `assert isinstance(llm, BaseChatModel)`. If `get_llm()` is tested with a `MagicMock` replacement, the test passes but D-13 assertion (1) fails at runtime.

**Why it happens:** `MagicMock()` is not a real `BaseChatModel` subclass.

**How to avoid:** In CI tests, patch `_generate` on the real class using `unittest.mock.patch.object(ChatAnthropic, "_generate", fake_generate)` — this keeps the real class hierarchy intact. Alternatively, build a `StubChatModel(BaseChatModel)` subclass that is returned from a mocked `provider.build()`.

**Warning signs:** Tests that verify provider behavior with `isinstance(llm, BaseChatModel)` passing against MagicMock.

---

### Pitfall 4: providers/ Module Imports LangGraph

**What goes wrong:** Adding `from langgraph.graph import StateGraph` in any providers/ file violates D-15 (stop at .invoke()) and creates unnecessary coupling.

**Why it happens:** Developers try to "prove" LangGraph compatibility in Phase 2.

**How to avoid:** `providers/` imports are limited to: `langchain_anthropic`, `langchain_openai`, `langchain_core`, `eeagentforge.config.models`, `os`, and `abc`. Any LangGraph import in providers/ is a defect.

---

### Pitfall 5: api_key_env Semantics — None vs Missing

**What goes wrong:** When `api_key_env` is `None` (not set in YAML), the provider should use its default env var. When `api_key_env` is set but the referenced env var is absent, it should raise `ValueError`. A simple `os.environ.get(definition.api_key_env)` without a None check on `definition.api_key_env` first will call `os.environ.get(None)` and raise `TypeError`.

**Why it happens:** Forgetting to guard against `api_key_env is None` before looking up the env var.

**How to avoid:**
```python
if definition.api_key_env is not None:
    api_key = os.environ.get(definition.api_key_env)
    if not api_key:
        raise ValueError(f"api_key_env={definition.api_key_env!r} ... not set")
    kwargs["api_key"] = api_key
# else: provider uses its own default env var (ANTHROPIC_API_KEY or OPENAI_API_KEY)
```

---

### Pitfall 6: extra="forbid" Breaks After Back-Patch

**What goes wrong:** If the back-patched fields are not added to the Pydantic model but ARE included in a YAML, `extra="forbid"` rejects them. Conversely, if the model has them but Phase 1 tests pass YAML with these fields as "extra" — they would previously have been rejected.

**Why it happens:** YAML fixtures with `base_url` or `headers` present before the model is updated.

**How to avoid:** Add all three fields to `AgentDefinition` before writing any test fixtures that use them. Verify Phase 1 tests still pass after the model extension (the 17 existing tests must remain green).

---

## Code Examples

Verified patterns from official sources:

### ChatAnthropic — All Three Custom Endpoint Params

```python
# Source: direct inspection of langchain_anthropic/chat_models.py wheel v1.4.0
# Field names confirmed: base_url (alias anthropic_api_url), api_key (alias anthropic_api_key), default_headers

from langchain_anthropic import ChatAnthropic

# Minimal — reads ANTHROPIC_API_KEY from env
llm = ChatAnthropic(model="claude-opus-4-6")

# With all custom endpoint params
llm = ChatAnthropic(
    model="claude-opus-4-6",
    base_url="https://company.internal/anthropic",  # overrides ANTHROPIC_API_URL
    api_key="sk-ant-xxx",  # or read from env var manually
    default_headers={"X-Corp-Tenant": "team-a"},
)
```

### ChatOpenAI — All Three Custom Endpoint Params

```python
# Source: direct inspection of langchain_openai/chat_models/base.py wheel v1.1.12
# BaseChatOpenAI fields: base_url (alias openai_api_base), api_key (alias openai_api_key), default_headers

from langchain_openai import ChatOpenAI

# Minimal — reads OPENAI_API_KEY from env
llm = ChatOpenAI(model="gpt-4o")

# With all custom endpoint params
llm = ChatOpenAI(
    model="gpt-4o",
    base_url="https://company.internal/v1",  # alias: openai_api_base
    api_key="sk-xxx",
    default_headers={"X-Corp-Tenant": "team-a"},
)
```

### CI Test — Patch _generate on Real Class

```python
# Source: langchain_core/language_models/fake_chat_models.py pattern v1.2.23
# This preserves isinstance(llm, BaseChatModel) == True while avoiding HTTP calls

import pytest
from unittest.mock import patch, MagicMock
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.callbacks import CallbackManagerForLLMRun
from eeagentforge.config.models import AgentDefinition
from eeagentforge.providers.registry import get_llm


def _fake_generate(self, messages, stop=None, run_manager=None, **kwargs):
    return ChatResult(generations=[ChatGeneration(message=AIMessage(content="stub"))])


def test_anthropic_returns_basechatmodel():
    defn = AgentDefinition(model="anthropic/claude-opus-4-6")
    from langchain_anthropic import ChatAnthropic
    from langchain_core.language_models.chat_models import BaseChatModel
    with patch.object(ChatAnthropic, "_generate", _fake_generate):
        llm = get_llm(defn)
        assert isinstance(llm, BaseChatModel)
        result = llm.invoke("hello")
        assert isinstance(result, AIMessage)
        assert result.content == "stub"
```

### Swap Invariant Test (D-14)

```python
# Same AgentDefinition exercises both providers and both pass — LLM-03 requirement
import pytest
from unittest.mock import patch
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from eeagentforge.config.models import AgentDefinition
from eeagentforge.providers.registry import get_llm

FAKE_RESULT = ChatResult(
    generations=[ChatGeneration(message=AIMessage(content="ok"))]
)


@pytest.mark.parametrize("model_str,patch_target", [
    ("anthropic/claude-opus-4-6", "langchain_anthropic.ChatAnthropic._generate"),
    ("openai/gpt-4o", "langchain_openai.ChatOpenAI._generate"),
])
def test_swap_invariant(model_str: str, patch_target: str) -> None:
    """Same AgentDefinition config (all except model:) works for both providers."""
    defn = AgentDefinition(
        model=model_str,
        system_prompt="You are a test agent.",
        tools=[],
    )
    with patch(patch_target, lambda self, *a, **kw: FAKE_RESULT):
        llm = get_llm(defn)
        result = llm.invoke("ping")
        assert result.content == "ok"
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| langchain-anthropic 0.3.x | 1.4.0 (1.x series) | Early 2026 | API surface is the same (base_url, api_key, default_headers) but package version numbering jumped to 1.x. No breaking changes to constructor params relevant to Phase 2. |
| langchain-openai 0.3.x | 1.1.12 (1.x series) | Early 2026 | Same — 1.x is current stable. |
| langchain-core 0.3.x | 1.2.23 | Early 2026 | Import paths unchanged: `from langchain_core.language_models.chat_models import BaseChatModel` still works. |
| `ConversationBufferMemory` / `AgentExecutor` | LangGraph StateGraph + checkpointing | langchain 0.3+ | Legacy classes removed from standard usage. Phase 2 is not affected (no agent loop in Phase 2), but Phase 3 must not use them. |

**Deprecated/outdated (relevant to Phase 2):**

- `langchain.llms.*` (legacy text-completion classes): Do not import. Use `langchain_core.language_models.chat_models.BaseChatModel`.
- 0.3.x pinning for langchain-anthropic / langchain-openai: Both packages have moved to 1.x. Do not pin to 0.3.x.
- `LLMChain`: Legacy. Use LCEL or LangGraph nodes. Not relevant to Phase 2 but avoid importing.

---

## Claude's Discretion Recommendations

These were marked as Claude's discretion in CONTEXT.md. Research supports the following recommendations:

### 1. How to pass headers to each provider's underlying HTTP client

**Recommendation:** Use `default_headers` constructor parameter directly on both `ChatAnthropic` and `ChatOpenAI`. No `httpx` client manipulation needed.

**Evidence:** Both 1.x packages have `default_headers: Mapping[str, str] | None` as a direct field (confirmed from wheel inspection). For Anthropic this is line 805 of `chat_models.py`; for OpenAI line 757 of `chat_models/base.py`.

### 2. os.environ.get vs os.environ[key]

**Recommendation:** Use `os.environ.get(api_key_env)` followed by an explicit None/empty check that raises `ValueError` with a human-readable message. Do NOT use `os.environ[api_key_env]` (raises `KeyError` with no context).

```python
api_key = os.environ.get(definition.api_key_env)
if not api_key:
    raise ValueError(
        f"api_key_env={definition.api_key_env!r} is set in agent config "
        f"but environment variable {definition.api_key_env!r} is not set or is empty."
    )
```

### 3. Stateless vs stateful provider classes

**Recommendation:** Stateless (no `__init__` args). Both `AnthropicProvider` and `OpenAIProvider` read everything they need from the `AgentDefinition` passed to `build()`. This makes them safe to use as singleton instances in `PROVIDERS` dict.

### 4. Test file layout

**Recommendation:** Single `tests/providers/test_providers.py` file. Phase 2 has a small, focused test surface (4 scenarios per D-13, swap invariant test). Splitting into per-provider files adds directory structure without benefit at this scale. If Phase 3 adds many more provider tests, revisit.

---

## Open Questions

1. **langchain-core 1.x import path stability**
   - What we know: `from langchain_core.language_models.chat_models import BaseChatModel` is the documented canonical import path and is present in 1.2.23.
   - What's unclear: Whether any re-exports from top-level `langchain_core` (without sub-path) exist.
   - Recommendation: Use the full import path. It is stable.

2. **ChatOpenAI custom base_url warning behavior**
   - What we know: The 1.1.12 source says `stream_usage` is disabled when `openai_api_base` is set, because many OpenAI-compatible APIs don't support streaming token usage.
   - What's unclear: Whether there are other behavioral differences when `base_url` is set.
   - Recommendation: Phase 2 does not use streaming (stops at `.invoke()`). Not a blocker. Document for Phase 3.

3. **pytest-mock vs unittest.mock.patch**
   - What we know: Both achieve the same result for `_generate` patching. `pytest-mock` provides a cleaner `mocker` fixture interface.
   - What's unclear: Whether the project prefers one style.
   - Recommendation: Use `unittest.mock.patch` (stdlib) to avoid adding `pytest-mock` as a dev dependency. If the team already uses `mocker`, adopt it.

---

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Python 3.11 | langchain-anthropic 1.4.0 (requires >=3.10) | Yes | 3.11.15 | — |
| uv | Package management | Yes | available in PATH | pip if needed |
| langchain-anthropic | AnthropicProvider.build() | No (not yet installed) | — | Install via `uv add` in Wave 0 |
| langchain-openai | OpenAIProvider.build() | No (not yet installed) | — | Install via `uv add` in Wave 0 |
| ANTHROPIC_API_KEY | AnthropicProvider integration test | CI: not needed (patched) | — | Patch _generate for CI; set in .env for local |
| OPENAI_API_KEY | OpenAIProvider integration test | CI: not needed (patched) | — | Patch _generate for CI; set in .env for local |

**Missing dependencies with no fallback:**
- None — all missing packages can be installed via uv; API key env vars are not needed in CI (patched).

**Missing dependencies with fallback:**
- `langchain-anthropic` and `langchain-openai`: Install in Wave 0 task via `uv add`. CI tests patch `_generate` so no real API calls are made.

---

## Validation Architecture

### Test Framework

| Property | Value |
|----------|-------|
| Framework | pytest 8.x (already in pyproject.toml dev dependencies) |
| Config file | `eeagentforge/pyproject.toml` — `[tool.pytest.ini_options]` with `testpaths = ["tests"]`, `asyncio_mode = "auto"` |
| Quick run command | `cd eeagentforge && uv run pytest tests/providers/ -q` |
| Full suite command | `cd eeagentforge && uv run pytest tests/ -q` |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| LLM-01 | get_llm() returns BaseChatModel for AnthropicProvider | unit | `pytest tests/providers/test_providers.py::test_anthropic_returns_basechatmodel -x` | Wave 0 |
| LLM-01 | get_llm() returns BaseChatModel for OpenAIProvider | unit | `pytest tests/providers/test_providers.py::test_openai_returns_basechatmodel -x` | Wave 0 |
| LLM-02 | Changing model field in AgentDefinition switches provider | unit | `pytest tests/providers/test_providers.py::test_swap_invariant -x` | Wave 0 |
| LLM-03 | Same AgentDefinition config runs on both providers and both pass | unit | `pytest tests/providers/test_providers.py::test_swap_invariant -x` (parametrized) | Wave 0 |
| LLM-04 | Tool call format difference is invisible — AIMessage returned regardless of provider | unit | `pytest tests/providers/test_providers.py::test_invoke_returns_aimessage -x` | Wave 0 |
| D-13 | custom base_url passed through to provider constructor | unit | `pytest tests/providers/test_providers.py::test_custom_base_url_passed_through -x` | Wave 0 |
| D-13 | custom api_key_env passed through and env var resolved | unit | `pytest tests/providers/test_providers.py::test_custom_api_key_env -x` | Wave 0 |
| D-13 | custom headers passed through | unit | `pytest tests/providers/test_providers.py::test_custom_headers_passed_through -x` | Wave 0 |
| D-13 | unknown provider prefix raises ValueError | unit | `pytest tests/providers/test_providers.py::test_unknown_provider_raises -x` | Wave 0 |
| D-06 | Existing Phase 1 tests still pass after AgentDefinition back-patch | regression | `pytest tests/config/ -q` | Exists (17 tests) |
| D-04 | AgentDefinition with no endpoint fields (None defaults) loads from YAML | unit | `pytest tests/providers/test_providers.py::test_agentdefinition_defaults -x` | Wave 0 |

### Sampling Rate

- **Per task commit:** `cd eeagentforge && uv run pytest tests/providers/ -q`
- **Per wave merge:** `cd eeagentforge && uv run pytest tests/ -q` (includes Phase 1 regression)
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps

- [ ] `tests/providers/__init__.py` — empty init for pytest discovery
- [ ] `tests/providers/test_providers.py` — all Phase 2 test functions (Wave 0 RED state)
- [ ] `eeagentforge/providers/__init__.py` — empty init
- [ ] `eeagentforge/providers/base.py` — stub with `pass`
- [ ] `eeagentforge/providers/anthropic.py` — stub
- [ ] `eeagentforge/providers/openai.py` — stub
- [ ] `eeagentforge/providers/registry.py` — stub
- [ ] Package install: `cd eeagentforge && uv add "langchain-anthropic>=1.4.0" "langchain-openai>=1.1.12"`

---

## Sources

### Primary (HIGH confidence)

- Direct wheel inspection: `langchain_anthropic/chat_models.py` from `langchain_anthropic-1.4.0-py3-none-any.whl` (PyPI) — ChatAnthropic constructor params: `model`, `api_key` (alias `anthropic_api_key`), `base_url` (alias `anthropic_api_url`), `default_headers`
- Direct wheel inspection: `langchain_openai/chat_models/base.py` from `langchain_openai-1.1.12-py3-none-any.whl` (PyPI) — BaseChatOpenAI constructor params: `model` (alias `model_name`), `api_key` (alias `openai_api_key`), `base_url` (alias `openai_api_base`), `default_headers`
- Direct wheel inspection: `langchain_core/language_models/fake_chat_models.py` from `langchain_core-1.2.23-py3-none-any.whl` (PyPI) — official FakeListChatModel / FakeMessagesListChatModel subclass pattern
- PyPI JSON API (`https://pypi.org/pypi/{package}/json`) via Python urllib — version verification for langchain-anthropic (1.4.0), langchain-openai (1.1.12), langchain-core (1.2.23), pytest-mock (3.15.1)
- Live execution in project venv (Python 3.11.15, pydantic 2.12.5) — Pydantic Optional field back-patch behavior verified

### Secondary (MEDIUM confidence)

- CONTEXT.md `02-CONTEXT.md` — All architectural decisions (D-01 through D-17) sourced directly from user decisions
- Phase 1 artifacts: `eeagentforge/config/models.py`, `tests/config/test_models.py`, `tests/conftest.py` — existing code patterns to extend

### Tertiary (LOW confidence)

- None — all critical claims verified from primary sources.

---

## Project Constraints (from CLAUDE.md)

| Constraint | Source | Impact on Phase 2 |
|------------|--------|-------------------|
| Python + LangGraph + mem0 + FastAPI + Web UI — decided, no change | CLAUDE.md §Constraints | Use langchain-* packages, not alternatives |
| LLM inference backend must be specified in YAML config, not hardcoded | CLAUDE.md §Constraints | get_llm() reads definition.model — correct |
| Agent characteristics defined via YAML config only | CLAUDE.md §Constraints | No provider hardcoding anywhere outside providers/ |
| v1 scope: framework + 1 agent + management UI | CLAUDE.md §Constraints | Phase 2 implements only Anthropic + OpenAI (D-01) |
| No yaml.load() — always yaml.safe_load() | CLAUDE.md §What NOT to Use / CONTEXT.md | Already enforced in Phase 1; do not change |
| No langchain.llms.* legacy classes | CLAUDE.md §What NOT to Use | Use BaseChatModel from langchain_core |
| No openai SDK directly in LangGraph nodes | CLAUDE.md §What NOT to Use | Use langchain-openai (ChatOpenAI) instead |
| No AgentExecutor or LLMChain | CLAUDE.md §What NOT to Use | Phase 2 has no agent loop — not a risk |
| TDD mandate: RED-GREEN-REFACTOR, 80% coverage | CLAUDE.md §TDD Mandate | Wave 0 creates failing tests first; implementation in Wave 1 |
| No hardcoded secrets — use environment variables | CLAUDE.md §Security | api_key_env pattern: read from env var, never hardcode |
| OWASP Top 10 compliance | CLAUDE.md §Security | No user input goes into API calls in Phase 2 — low risk |
| Immutable patterns, no mutation | CLAUDE.md rules/coding-style.md | Provider.build() returns new BaseChatModel — no mutation |
| Files <800 lines, functions <50 lines | CLAUDE.md rules/coding-style.md | providers/ files will be 50-80 lines each — well within limits |

---

## Metadata

**Confidence breakdown:**

- Standard stack: HIGH — versions confirmed from PyPI JSON API; constructor APIs confirmed from direct wheel source inspection
- Architecture: HIGH — locked decisions from CONTEXT.md; patterns verified against official source
- Pitfalls: HIGH — verified through direct code inspection and Python execution in project venv
- Mock strategy: HIGH — pattern confirmed from langchain-core's own `fake_chat_models.py`

**Research date:** 2026-04-01
**Valid until:** 2026-05-01 (stable packages; re-verify version numbers before install if >30 days pass)
