# eeagentforge/config/models.py
"""AgentDefinition and MemoryConfig Pydantic v2 models.

These are the core data contracts for eeAgentForge. Every downstream component
(Phase 2 LLM factory, Phase 3 runtime, Phase 4 memory) consumes AgentDefinition
as its input. The schema must not change between phases — only new optional fields
with defaults may be added.
"""
from __future__ import annotations

from pathlib import Path
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

# All valid provider prefixes for v1. Shared across validators.
VALID_PREFIXES: tuple[str, ...] = ("anthropic/", "openai/", "google/", "ollama/")


def _validate_provider_string(v: Optional[str]) -> Optional[str]:
    """Shared validator: ensure string matches 'provider/model_id' format with a valid prefix.

    Used by model, extraction_model, and embedder fields.
    Returns None unchanged (those fields are optional).
    Raises ValueError with human-readable message if prefix is invalid.
    """
    if v is None:
        return v
    if not any(v.startswith(p) for p in VALID_PREFIXES):
        prefix = v.split("/")[0] if "/" in v else v
        raise ValueError(
            f"invalid provider prefix '{prefix}/' — "
            f"valid: anthropic, openai, google, ollama"
        )
    return v


class MemoryConfig(BaseModel):
    """Memory configuration block for an agent.

    Corresponds to the 'memory:' YAML block.
    Phase 4 adds the mem0 implementation against this schema — no Phase 4 schema changes needed.
    """

    model_config = ConfigDict(extra="forbid")

    strategy: Literal["none", "session_only", "persistent"] = "session_only"
    """Memory persistence strategy. Defaults to session_only (in-memory, single session)."""

    vector_store: Literal["chroma", "qdrant"] = "chroma"
    """Vector store backend for persistent memory. Defaults to chroma (zero-infra local)."""

    extraction_model: Optional[str] = None
    """Optional model for extracting facts from conversation turns. Same provider/model_id format."""

    embedder: Optional[str] = None
    """Optional embedding model for vector storage. Same provider/model_id format."""

    @field_validator("extraction_model", "embedder", mode="before")
    @classmethod
    def validate_optional_model(cls, v: Optional[str]) -> Optional[str]:
        """Validate provider prefix on optional model string fields."""
        return _validate_provider_string(v)


class AgentDefinition(BaseModel):
    """Complete definition of an agent loaded from a YAML config file.

    This is the primary data contract for eeAgentForge. All downstream phases
    receive an AgentDefinition and must not accept raw dicts or YAML strings.

    Only `model` is required. All other fields have defaults.
    """

    model_config = ConfigDict(extra="forbid")

    # Required
    model: str
    """LLM provider and model ID in 'provider/model_id' format. Required.
    Valid prefixes: anthropic/, openai/, google/, ollama/
    Examples: anthropic/claude-opus-4-6, openai/gpt-4o, ollama/llama3
    """

    # Optional with defaults
    agent_id: str = ""
    """Unique identifier for this agent. Auto-derived from YAML filename stem if omitted."""

    name: str = ""
    """Human-readable display name. Defaults to agent_id if omitted."""

    system_prompt: str = "You are a helpful assistant."
    """System prompt injected at the start of every conversation."""

    tools: list[str] = Field(default_factory=list)
    """Whitelist of tool names this agent is allowed to use. Default: empty (no tools)."""

    memory: MemoryConfig = Field(default_factory=MemoryConfig)
    """Memory configuration block. Defaults to session_only / chroma."""

    max_steps: int = Field(default=25, gt=0)
    """Maximum ReAct loop steps before forced termination. Must be > 0. Default: 25."""

    schema_version: Literal["1.0"] = "1.0"
    """Schema version for forward-compatibility. Current: 1.0"""

    # Optional endpoint override fields (Phase 2 back-patch)

    base_url: str | None = None
    """Custom API endpoint URL. When set, overrides the provider's default endpoint.
    Use for company-internal proxies, self-hosted instances, or OpenAI-compatible endpoints.
    Example: https://company.internal/v1
    """

    api_key_env: str | None = None
    """Name of the environment variable holding the API key. When set, the provider reads
    os.environ.get(api_key_env) at construction time and raises ValueError if the var is unset
    or empty. When None, each provider falls back to its default env var
    (ANTHROPIC_API_KEY or OPENAI_API_KEY).
    Example: COMPANY_OPENAI_KEY
    """

    headers: dict[str, str] | None = None
    """Custom HTTP headers passed to every API request via default_headers constructor param.
    When None, no extra headers are added.
    Example: {"X-Corp-Tenant": "team-a", "X-Request-Source": "eeagentforge"}
    """

    # Validators

    @field_validator("model", mode="before")
    @classmethod
    def validate_model_prefix(cls, v: str) -> str:
        """Validate that model string starts with a known provider prefix."""
        result = _validate_provider_string(v)
        assert result is not None  # model is required, never None
        return result

    @model_validator(mode="after")
    def apply_name_default(self) -> AgentDefinition:
        """Set name = agent_id if name is empty and agent_id is set."""
        if self.agent_id and not self.name:
            self.name = self.agent_id
        return self

    # Class methods

    @classmethod
    def from_yaml(cls, path: Path | str, *, agent_id: str = "") -> AgentDefinition:
        """Load and validate an AgentDefinition from a YAML file.

        Args:
            path: Path to the YAML config file (.yaml or .yml).
            agent_id: Override for agent_id. If not provided, derived from filename stem.

        Returns:
            Validated AgentDefinition instance.

        Raises:
            FileNotFoundError: If path does not exist.
            ValueError: If YAML is malformed or fails schema validation.
                        Message is human-readable (not a raw Pydantic traceback).
                        Format: "config.field.path: message\\n..."
        """
        import yaml  # noqa: PLC0415 — lazy import keeps startup clean
        from eeagentforge.config.errors import format_validation_errors  # noqa: PLC0415

        path = Path(path)

        with open(path, "r", encoding="utf-8") as fh:
            # yaml.safe_load returns None for empty files — guard with `or {}`
            # SECURITY: yaml.safe_load() only — yaml.load() is forbidden (code execution risk)
            raw: dict = yaml.safe_load(fh) or {}  # type: ignore[assignment]

        if not isinstance(raw, dict):
            raise ValueError("config: YAML root must be a mapping (key: value pairs)")

        # Derive agent_id from filename if not provided explicitly and not in YAML
        resolved_id = agent_id or raw.get("agent_id") or path.stem
        raw["agent_id"] = resolved_id

        try:
            return cls.model_validate(raw)
        except ValidationError as exc:
            raise ValueError(format_validation_errors(exc)) from exc

    @classmethod
    def from_yaml_string(cls, yaml_str: str) -> "AgentDefinition":
        """Parse and validate an AgentDefinition from a YAML string.

        Used by POST /agents endpoint which receives YAML as a JSON field value,
        not as a file path. Avoids temp file creation (Pitfall 7 in 06-RESEARCH.md).

        Args:
            yaml_str: YAML content as a Python string.

        Returns:
            Validated AgentDefinition.

        Raises:
            ValueError: If YAML is syntactically invalid or fails schema validation.
        """
        import yaml as yaml_lib  # avoid shadowing the module name
        try:
            raw = yaml_lib.safe_load(yaml_str)
        except yaml_lib.YAMLError as exc:
            raise ValueError(f"YAML syntax error: {exc}") from exc
        if not isinstance(raw, dict):
            raise ValueError("YAML content must be a mapping (dict), not a scalar or list")
        try:
            return cls.model_validate(raw)
        except Exception as exc:
            raise ValueError(str(exc)) from exc
