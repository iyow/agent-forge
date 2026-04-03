# eeagentforge/memory/manager.py
"""AsyncMemory factory for eeAgentForge.

get_memory(definition) is the only public entry point. It returns:
- None for strategy 'none' or 'session_only' (no mem0 involvement)
- AsyncMemory instance for strategy 'persistent' (qdrant local backend)

Design decisions applied:
- D-07, D-08, D-09: TOP_K=5 module-level constant; enforced via limit= on search()
- D-06: agent isolation via agent_id=definition.agent_id (not user_id)
- D-14: only 'persistent' strategy activates mem0
- Claude's Discretion: raise ValueError for empty agent_id (Pitfall 4 prevention)
- Claude's Discretion: memory module in eeagentforge/memory/ (mirrors providers/ pattern)
"""
from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Optional

from eeagentforge.config.models import AgentDefinition

if TYPE_CHECKING:
    from mem0 import AsyncMemory as AsyncMemoryType  # type annotation only — no runtime import

logger = logging.getLogger(__name__)

TOP_K: int = 5
"""Maximum number of memories retrieved per search call.

Enforces token budget (D-07, D-08) by limiting the mem0 search() results
to the top-5 most relevant entries. Controlled via limit= parameter on search().
Not YAML-configurable in v1 — promote to AgentDefinition.memory.top_k in Phase 5+ if needed.
"""

_PROVIDER_MAP: dict[str, str] = {
    "anthropic/": "anthropic",
    "openai/":    "openai",
    "ollama/":    "ollama",
    "google/":    "google",
}


def _mem0_provider(model_string: Optional[str]) -> tuple[str, str]:
    """Map AgentDefinition model string to (mem0_provider, model_id) tuple.

    Example: "anthropic/claude-opus-4-6" -> ("anthropic", "claude-opus-4-6")
    Falls back to ("openai", model_string) for unknown prefixes.

    Returns:
        Tuple of (provider_name, model_id_without_prefix)
    """
    if model_string is None:
        return "openai", "gpt-4o-mini"
    for prefix, provider in _PROVIDER_MAP.items():
        if model_string.startswith(prefix):
            model_id = model_string[len(prefix):]
            return provider, model_id
    # Unknown prefix — fall back to openai as default
    return "openai", model_string


def get_memory(definition: AgentDefinition) -> Optional["AsyncMemoryType"]:
    """Build an AsyncMemory instance from AgentDefinition, or return None.

    Returns None for strategy 'none' and 'session_only'.
    Returns an AsyncMemory instance for strategy 'persistent'.

    Args:
        definition: Validated AgentDefinition. Reads definition.memory and definition.agent_id.

    Returns:
        AsyncMemory instance configured with qdrant local backend, or None.

    Raises:
        ValueError: If strategy is 'persistent' and agent_id is empty string.
                    mem0 requires a non-empty isolation ID for scoped search/add.
    """
    strategy = definition.memory.strategy

    # D-14: only 'persistent' activates mem0; 'none' and 'session_only' return None
    if strategy != "persistent":
        return None

    # Guard: persistent agents must have a non-empty agent_id (Pitfall 4 from RESEARCH.md)
    if not definition.agent_id:
        raise ValueError(
            "agent_id must be non-empty for persistent memory strategy. "
            "Set agent_id in your YAML config or pass agent_id= to AgentDefinition."
        )

    # Lazy import — keeps mem0 off the import-time critical path for non-persistent agents
    from mem0 import AsyncMemory  # noqa: PLC0415
    from mem0.configs.base import (  # noqa: PLC0415
        EmbedderConfig,
        LlmConfig,
        MemoryConfig as Mem0MemoryConfig,
        VectorStoreConfig,
    )

    # Extraction LLM: use extraction_model if specified, otherwise fall back to agent model
    extraction_model_str = definition.memory.extraction_model or definition.model
    extraction_provider, extraction_model_id = _mem0_provider(extraction_model_str)

    # Embedder: use embedder field if specified, otherwise default to openai text-embedding-3-small
    # openai embedder is the mem0 default and requires OPENAI_API_KEY at runtime.
    if definition.memory.embedder:
        embedder_provider, _ = _mem0_provider(definition.memory.embedder)
    else:
        embedder_provider = "openai"

    config = Mem0MemoryConfig(
        vector_store=VectorStoreConfig(
            provider="qdrant",
            config={
                # Per-agent collection: isolation at the vector store level
                "collection_name": f"eeagentforge_{definition.agent_id}",
                # Local file path — zero infrastructure required for v1
                "path": "/tmp/qdrant",
                # CRITICAL: on_disk=True ensures memories persist across process restarts
                # Default is False (in-memory only) — Pitfall 1 from RESEARCH.md
                "on_disk": True,
            },
        ),
        llm=LlmConfig(
            provider=extraction_provider,
            config={"model": extraction_model_id},
        ),
        embedder=EmbedderConfig(
            provider=embedder_provider,
            config={},  # uses provider default (text-embedding-3-small for openai)
        ),
    )

    logger.debug(
        "Creating AsyncMemory for agent_id=%r with %s extraction LLM and qdrant backend",
        definition.agent_id,
        extraction_provider,
    )
    return AsyncMemory(config)
