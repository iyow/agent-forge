# tests/providers/conftest.py
"""Provider test fixtures — sets dummy env vars so providers construct without real API keys.

These fixtures ensure CI tests can construct ChatAnthropic and ChatOpenAI instances
without real API keys in the environment. The _generate method is patched in tests
to avoid actual API calls.
"""
import os
import pytest


@pytest.fixture(autouse=True)
def dummy_api_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    """Set placeholder API keys for provider construction in tests.

    ChatOpenAI (langchain-openai 1.1.12) validates API key at construction time.
    ChatAnthropic accepts missing keys at construction (validates at call time).
    Setting placeholders here allows both providers to construct successfully.
    The actual values are never sent to any API — _generate is patched in tests.
    """
    # Only set if not already set (preserve real keys if developer has them)
    if not os.environ.get("OPENAI_API_KEY"):
        monkeypatch.setenv("OPENAI_API_KEY", "sk-fake-for-testing")
    if not os.environ.get("ANTHROPIC_API_KEY"):
        monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-fake-for-testing")
    if not os.environ.get("GOOGLE_API_KEY"):
        monkeypatch.setenv("GOOGLE_API_KEY", "fake-google-key-for-testing")
    # Note: Ollama requires NO API key — it is a local service (D-33)
