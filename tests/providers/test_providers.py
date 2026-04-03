# tests/providers/test_providers.py
"""Phase 2 provider tests — RED state in Wave 0, GREEN after Wave 1 implementation.

Test coverage map:
  LLM-01: test_anthropic_returns_basechatmodel, test_openai_returns_basechatmodel
  LLM-02: test_swap_invariant (parametrized — same AgentDefinition, different model key)
  LLM-03: test_swap_invariant (both parametrize branches must pass)
  LLM-04: test_invoke_returns_aimessage (AIMessage returned regardless of provider)
  D-13:   test_custom_base_url_anthropic, test_custom_base_url_openai,
          test_custom_api_key_env, test_custom_headers_passed_through
  Extra:  test_unknown_provider_raises, test_agentdefinition_endpoint_defaults
"""
from __future__ import annotations

import os
from typing import Any
from unittest.mock import patch

import pytest
from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from eeagentforge.config.models import AgentDefinition
from eeagentforge.providers.registry import get_llm


# ---------------------------------------------------------------------------
# Shared stub: override _generate on real class to avoid HTTP calls.
# Preserves isinstance(llm, BaseChatModel) == True.
# ---------------------------------------------------------------------------

def _fake_generate(
    self: Any,
    messages: list[BaseMessage],
    stop: list[str] | None = None,
    run_manager: CallbackManagerForLLMRun | None = None,
    **kwargs: Any,
) -> ChatResult:
    """Deterministic stub — returns AIMessage without any HTTP call."""
    return ChatResult(
        generations=[ChatGeneration(message=AIMessage(content="stub response"))]
    )


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

def make_anthropic_defn(**overrides: Any) -> AgentDefinition:
    defaults: dict[str, Any] = {"model": "anthropic/claude-opus-4-6"}
    defaults.update(overrides)
    return AgentDefinition(**defaults)


def make_openai_defn(**overrides: Any) -> AgentDefinition:
    defaults: dict[str, Any] = {"model": "openai/gpt-4o"}
    defaults.update(overrides)
    return AgentDefinition(**defaults)


# ---------------------------------------------------------------------------
# LLM-01: get_llm() returns a BaseChatModel for each provider
# ---------------------------------------------------------------------------

def test_anthropic_returns_basechatmodel() -> None:
    """get_llm() with anthropic/... prefix returns a BaseChatModel instance."""
    from langchain_anthropic import ChatAnthropic

    defn = make_anthropic_defn()
    with patch.object(ChatAnthropic, "_generate", _fake_generate):
        llm = get_llm(defn)
    assert isinstance(llm, BaseChatModel)


def test_openai_returns_basechatmodel() -> None:
    """get_llm() with openai/... prefix returns a BaseChatModel instance."""
    from langchain_openai import ChatOpenAI

    defn = make_openai_defn()
    with patch.object(ChatOpenAI, "_generate", _fake_generate):
        llm = get_llm(defn)
    assert isinstance(llm, BaseChatModel)


# ---------------------------------------------------------------------------
# LLM-04: .invoke() returns AIMessage regardless of provider
# ---------------------------------------------------------------------------

def test_invoke_returns_aimessage() -> None:
    """llm.invoke() returns an AIMessage for both providers (tool format invisible)."""
    from langchain_anthropic import ChatAnthropic
    from langchain_openai import ChatOpenAI

    for defn, cls in [
        (make_anthropic_defn(), ChatAnthropic),
        (make_openai_defn(), ChatOpenAI),
    ]:
        with patch.object(cls, "_generate", _fake_generate):
            llm = get_llm(defn)
            result = llm.invoke("ping")
        assert isinstance(result, AIMessage), f"Expected AIMessage for {defn.model}"
        assert result.content == "stub response"


# ---------------------------------------------------------------------------
# LLM-02 + LLM-03: Swap invariant — same config, different model key
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "model_str,provider_cls_path",
    [
        ("anthropic/claude-opus-4-6", "langchain_anthropic.ChatAnthropic"),
        ("openai/gpt-4o", "langchain_openai.ChatOpenAI"),
        ("google/gemini-2.0-flash", "langchain_google_genai.ChatGoogleGenerativeAI"),
        ("ollama/llama3", "langchain_ollama.ChatOllama"),
    ],
)
def test_swap_invariant(model_str: str, provider_cls_path: str) -> None:
    """Same AgentDefinition config works for both providers by changing only model:."""
    defn = AgentDefinition(
        model=model_str,
        system_prompt="You are a test agent.",
        tools=[],
    )
    with patch(f"{provider_cls_path}._generate", _fake_generate):
        llm = get_llm(defn)
        result = llm.invoke("hello")
    assert isinstance(result, AIMessage)
    assert result.content == "stub response"


# ---------------------------------------------------------------------------
# D-13: Custom endpoint fields passed through to provider constructor
# ---------------------------------------------------------------------------

def test_custom_base_url_anthropic() -> None:
    """base_url is forwarded to ChatAnthropic constructor."""
    from langchain_anthropic import ChatAnthropic

    defn = make_anthropic_defn(base_url="https://proxy.internal/anthropic")
    with patch.object(ChatAnthropic, "_generate", _fake_generate):
        llm = get_llm(defn)
    assert isinstance(llm, ChatAnthropic)
    # Verify the custom URL was stored on the instance
    # ChatAnthropic exposes it as anthropic_api_url or base_url attribute
    stored = getattr(llm, "anthropic_api_url", None) or getattr(llm, "base_url", None)
    assert stored == "https://proxy.internal/anthropic", (
        f"Expected base_url to be forwarded, got: {stored!r}"
    )


def test_custom_base_url_openai() -> None:
    """base_url is forwarded to ChatOpenAI constructor."""
    from langchain_openai import ChatOpenAI

    defn = make_openai_defn(base_url="https://proxy.internal/v1")
    with patch.object(ChatOpenAI, "_generate", _fake_generate):
        llm = get_llm(defn)
    assert isinstance(llm, ChatOpenAI)
    stored = getattr(llm, "openai_api_base", None) or getattr(llm, "base_url", None)
    assert stored == "https://proxy.internal/v1", (
        f"Expected base_url to be forwarded, got: {stored!r}"
    )


def test_custom_api_key_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """api_key_env resolves the env var and passes value to provider."""
    from langchain_anthropic import ChatAnthropic

    monkeypatch.setenv("MY_TEST_KEY", "sk-test-value")
    defn = make_anthropic_defn(api_key_env="MY_TEST_KEY")
    with patch.object(ChatAnthropic, "_generate", _fake_generate):
        llm = get_llm(defn)
    assert isinstance(llm, BaseChatModel)
    # The API key should be embedded in the client
    # We just verify no exception was raised and the instance was created


def test_custom_api_key_env_missing_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    """api_key_env set but env var absent raises ValueError with env var name."""
    monkeypatch.delenv("MY_MISSING_KEY", raising=False)
    defn = make_anthropic_defn(api_key_env="MY_MISSING_KEY")
    with pytest.raises(ValueError, match="MY_MISSING_KEY"):
        get_llm(defn)


def test_custom_headers_passed_through() -> None:
    """headers dict is forwarded to provider as default_headers."""
    from langchain_anthropic import ChatAnthropic

    custom_headers = {"X-Corp-Tenant": "team-a", "X-Request-Source": "eeagentforge"}
    defn = make_anthropic_defn(headers=custom_headers)
    with patch.object(ChatAnthropic, "_generate", _fake_generate):
        llm = get_llm(defn)
    assert isinstance(llm, BaseChatModel)
    # Verify custom headers stored (ChatAnthropic exposes as default_headers)
    stored = getattr(llm, "default_headers", None)
    assert stored is not None
    assert stored.get("X-Corp-Tenant") == "team-a"


# ---------------------------------------------------------------------------
# D-10 + D-13: Unknown provider prefix raises ValueError
# ---------------------------------------------------------------------------

def test_unknown_provider_raises() -> None:
    """get_llm() with unknown provider prefix raises ValueError with helpful message."""
    # Temporarily bypass VALID_PREFIXES by constructing directly via model_construct
    # (AgentDefinition.model_construct skips validators — allows injection of bad prefix)
    defn = AgentDefinition.model_construct(model="unknown/some-model")
    with pytest.raises(ValueError, match="unknown"):
        get_llm(defn)


# ---------------------------------------------------------------------------
# D-04 + D-06: AgentDefinition defaults — endpoint fields are None
# ---------------------------------------------------------------------------

def test_agentdefinition_endpoint_defaults() -> None:
    """AgentDefinition with no endpoint fields has base_url=None, api_key_env=None, headers=None."""
    defn = AgentDefinition(model="anthropic/claude-opus-4-6")
    assert defn.base_url is None
    assert defn.api_key_env is None
    assert defn.headers is None


# ---------------------------------------------------------------------------
# LLM-01 (extended): Gemini and Ollama providers return BaseChatModel
# ---------------------------------------------------------------------------

def test_gemini_returns_basechatmodel(monkeypatch: pytest.MonkeyPatch) -> None:
    """get_llm() with google/... prefix returns a BaseChatModel instance."""
    from langchain_google_genai import ChatGoogleGenerativeAI

    monkeypatch.setenv("GOOGLE_API_KEY", "fake-key-for-testing")
    defn = AgentDefinition(model="google/gemini-2.0-flash")
    with patch.object(ChatGoogleGenerativeAI, "_generate", _fake_generate):
        llm = get_llm(defn)
    assert isinstance(llm, BaseChatModel)


def test_ollama_returns_basechatmodel() -> None:
    """get_llm() with ollama/... prefix returns a BaseChatModel instance."""
    from langchain_ollama import ChatOllama

    defn = AgentDefinition(model="ollama/llama3")
    with patch.object(ChatOllama, "_generate", _fake_generate):
        llm = get_llm(defn)
    assert isinstance(llm, BaseChatModel)


def test_ollama_custom_base_url() -> None:
    """base_url is forwarded to ChatOllama as base_url constructor kwarg."""
    from langchain_ollama import ChatOllama

    defn = AgentDefinition(model="ollama/llama3", base_url="http://remote-ollama:11434")
    with patch.object(ChatOllama, "_generate", _fake_generate):
        llm = get_llm(defn)
    assert isinstance(llm, ChatOllama)
    stored = getattr(llm, "base_url", None)
    assert stored == "http://remote-ollama:11434", f"Expected base_url forwarded, got: {stored!r}"


def test_gemini_api_key_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """api_key_env resolves env var and passes to GeminiProvider."""
    from langchain_google_genai import ChatGoogleGenerativeAI

    monkeypatch.setenv("MY_GOOGLE_KEY", "fake-goog-value")
    defn = AgentDefinition(model="google/gemini-2.0-flash", api_key_env="MY_GOOGLE_KEY")
    with patch.object(ChatGoogleGenerativeAI, "_generate", _fake_generate):
        llm = get_llm(defn)
    assert isinstance(llm, BaseChatModel)
