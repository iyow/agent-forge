# eeagentforge/providers/base.py
"""Abstract base for all LLM provider builders."""
from __future__ import annotations

from abc import ABC, abstractmethod

from langchain_core.language_models.chat_models import BaseChatModel

from eeagentforge.config.models import AgentDefinition


class BaseLLMProvider(ABC):
    """Abstract base for all LLM provider builders.

    Stateless — no __init__ args. Instantiated once per provider in the registry.
    Every provider subclass must implement build().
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
            ValueError: If api_key_env is set but the referenced env var is missing
                        or empty.
        """
        ...
