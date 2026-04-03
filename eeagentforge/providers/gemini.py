# eeagentforge/providers/gemini.py
"""GeminiProvider — builds ChatGoogleGenerativeAI from AgentDefinition."""
from __future__ import annotations

import os
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel

from eeagentforge.config.models import AgentDefinition
from eeagentforge.providers.base import BaseLLMProvider


class GeminiProvider(BaseLLMProvider):
    """Builds a ChatGoogleGenerativeAI instance from an AgentDefinition.

    Uses langchain-google-genai 4.x (unified google-genai SDK).
    Supports: model prefix stripping, api_key_env resolution.
    Does NOT support: base_url (ChatGoogleGenerativeAI 4.x has no base_url param),
                      headers (no default_headers param in 4.x).
    """

    def build(self, definition: AgentDefinition) -> BaseChatModel:
        """Construct ChatGoogleGenerativeAI from definition fields.

        Args:
            definition: Validated agent config with model, api_key_env.

        Returns:
            ChatGoogleGenerativeAI instance ready for .invoke(), .stream(), .ainvoke().

        Raises:
            ValueError: If api_key_env is set but the referenced env var is absent or empty.
        """
        from langchain_google_genai import ChatGoogleGenerativeAI  # noqa: PLC0415

        # Strip provider prefix: 'google/gemini-2.0-flash' -> 'gemini-2.0-flash'
        model_id = definition.model.split("/", 1)[1]

        kwargs: dict[str, Any] = {"model": model_id}

        if definition.api_key_env is not None:
            api_key = os.environ.get(definition.api_key_env)
            if not api_key:
                raise ValueError(
                    f"api_key_env={definition.api_key_env!r} is set in agent config "
                    f"but environment variable {definition.api_key_env!r} is not set "
                    f"or is empty."
                )
            kwargs["api_key"] = api_key

        # Note: base_url and headers are not supported by ChatGoogleGenerativeAI 4.x.
        # Silently ignore if set — log a warning for developer awareness.
        if definition.base_url is not None:
            import logging  # noqa: PLC0415
            logging.getLogger(__name__).warning(
                "GeminiProvider: base_url is set but ChatGoogleGenerativeAI 4.x "
                "does not support base_url. Ignoring. Use Vertex AI params for custom endpoints."
            )

        return ChatGoogleGenerativeAI(**kwargs)
