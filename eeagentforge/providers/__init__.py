# eeagentforge/providers/__init__.py
"""LLM provider abstraction layer for eeAgentForge.

Public API:
    get_llm(definition: AgentDefinition) -> BaseChatModel
    BaseLLMProvider  (for type hints and subclassing)
"""
from eeagentforge.providers.base import BaseLLMProvider
from eeagentforge.providers.registry import PROVIDERS, get_llm

__all__ = ["BaseLLMProvider", "PROVIDERS", "get_llm"]
