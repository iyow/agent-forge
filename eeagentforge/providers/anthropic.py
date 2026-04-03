# eeagentforge/providers/anthropic.py
"""AnthropicProvider — builds ChatAnthropic from AgentDefinition."""
from __future__ import annotations

import os
from typing import Any

from langchain_anthropic import ChatAnthropic
from langchain_core.language_models.chat_models import BaseChatModel

from eeagentforge.config.models import AgentDefinition
from eeagentforge.providers.base import BaseLLMProvider


class AnthropicProvider(BaseLLMProvider):
    """Builds a ChatAnthropic instance from an AgentDefinition.

    Handles: model prefix stripping, custom base_url, api_key_env resolution,
    custom request headers.
    """

    def build(self, definition: AgentDefinition) -> BaseChatModel:
        """Construct ChatAnthropic from definition fields.

        Strips 'anthropic/' prefix from model string before passing to constructor.
        All three optional endpoint fields (base_url, api_key_env, headers) are
        forwarded when present.

        Args:
            definition: Validated agent config with model, base_url, api_key_env, headers.

        Returns:
            ChatAnthropic instance ready for .invoke(), .stream(), .ainvoke().

        Raises:
            ValueError: If api_key_env is set but the referenced env var is absent or empty.
        """
        # Strip provider prefix: 'anthropic/claude-opus-4-6' -> 'claude-opus-4-6'
        model_id = definition.model.split("/", 1)[1]

        kwargs: dict[str, Any] = {"model": model_id}

        if definition.base_url is not None:
            kwargs["base_url"] = definition.base_url

        if definition.api_key_env is not None:
            api_key = os.environ.get(definition.api_key_env)
            if not api_key:
                raise ValueError(
                    f"api_key_env={definition.api_key_env!r} is set in agent config "
                    f"but environment variable {definition.api_key_env!r} is not set "
                    f"or is empty."
                )
            kwargs["api_key"] = api_key

        if definition.headers is not None:
            kwargs["default_headers"] = definition.headers

        return ChatAnthropic(**kwargs)
