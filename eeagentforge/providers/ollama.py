# eeagentforge/providers/ollama.py
"""OllamaProvider — builds ChatOllama from AgentDefinition."""
from __future__ import annotations

from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel

from eeagentforge.config.models import AgentDefinition
from eeagentforge.providers.base import BaseLLMProvider


class OllamaProvider(BaseLLMProvider):
    """Builds a ChatOllama instance from an AgentDefinition.

    Uses langchain-ollama 1.x. ChatOllama connects to localhost:11434 by default.
    Supports: model prefix stripping, base_url override.
    No API key required — Ollama is a local service (D-33 from 07-CONTEXT.md).
    """

    def build(self, definition: AgentDefinition) -> BaseChatModel:
        """Construct ChatOllama from definition fields.

        Args:
            definition: Validated agent config with model, base_url.

        Returns:
            ChatOllama instance ready for .invoke(), .stream(), .ainvoke().
            Connection to Ollama daemon is deferred to first .invoke() call
            (validate_model_on_init=False is the default).
        """
        from langchain_ollama import ChatOllama  # noqa: PLC0415

        # Strip provider prefix: 'ollama/llama3' -> 'llama3'
        model_id = definition.model.split("/", 1)[1]

        kwargs: dict[str, Any] = {"model": model_id}

        # base_url overrides the default http://localhost:11434 (D-32)
        if definition.base_url is not None:
            kwargs["base_url"] = definition.base_url

        # No api_key for Ollama (D-33)

        return ChatOllama(**kwargs)
