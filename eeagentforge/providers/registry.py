# eeagentforge/providers/registry.py
"""Provider registry and get_llm() public factory function."""
from __future__ import annotations

from langchain_core.language_models.chat_models import BaseChatModel

from eeagentforge.config.models import AgentDefinition
from eeagentforge.providers.anthropic import AnthropicProvider
from eeagentforge.providers.base import BaseLLMProvider
from eeagentforge.providers.gemini import GeminiProvider
from eeagentforge.providers.ollama import OllamaProvider
from eeagentforge.providers.openai import OpenAIProvider

# Registry: provider key (from YAML model prefix) -> singleton provider instance.
# To add a new provider: add one line here and create a new provider module.
# Do NOT add if/elif chains anywhere — the registry is the only routing mechanism.
PROVIDERS: dict[str, BaseLLMProvider] = {
    "anthropic": AnthropicProvider(),
    "openai": OpenAIProvider(),
    "google": GeminiProvider(),
    "ollama": OllamaProvider(),
}


def get_llm(definition: AgentDefinition) -> BaseChatModel:
    """Factory: resolve LLM provider from AgentDefinition and return a BaseChatModel.

    Reads the provider prefix from definition.model (format: "provider/model_id"),
    looks up the registered provider, and calls provider.build(definition).

    Args:
        definition: Validated agent config. Reads definition.model for routing.

    Returns:
        BaseChatModel ready for .invoke(), .stream(), .ainvoke().

    Raises:
        ValueError: If the provider prefix in definition.model is not registered.
    """
    provider_key = definition.model.split("/", 1)[0]
    provider = PROVIDERS.get(provider_key)
    if provider is None:
        known = ", ".join(sorted(PROVIDERS.keys()))
        raise ValueError(
            f"Unknown provider prefix {provider_key!r} in model={definition.model!r}. "
            f"Registered providers: {known}. "
            f"To add a new provider, register it in "
            f"eeagentforge/providers/registry.py."
        )
    return provider.build(definition)
