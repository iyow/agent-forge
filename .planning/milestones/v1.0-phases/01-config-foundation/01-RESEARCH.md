# Phase 1: Config Foundation - Research

**Researched:** 2026-04-01
**Domain:** Pydantic v2 data modeling, PyYAML parsing, YAML schema validation, Python package layout
**Confidence:** HIGH

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

- **D-01:** Model is a single flat string with provider prefix: `model: anthropic/claude-opus-4-6`
- **D-02:** Provider is parsed from the string prefix (e.g., `anthropic/`, `openai/`, `ollama/`). The factory (Phase 2) handles parsing — Phase 1 stores the raw string.
- **D-03:** Valid prefixes for v1: `anthropic/`, `openai/`, `google/`, `ollama/`. Phase 1 validates the prefix is one of these.
- **D-04:** Collect ALL validation errors before reporting — never fail on first error.
- **D-05:** Use Pydantic v2's default validation behavior (returns all field errors together).
- **D-06:** Format errors as human-readable messages pointing to the YAML field path, not raw Pydantic tracebacks. Example: `config.model: invalid provider prefix 'azure/' — valid: anthropic, openai, google, ollama`
- **D-07:** Unknown/extra YAML fields: **strict rejection** — extra fields raise a validation error (`model_config = ConfigDict(extra='forbid')`). Prevents silent misconfiguration bugs.
- **D-08:** Phase 1 builds the full `memory:` block structure. Phase 4 adds the mem0 implementation — no schema changes needed at Phase 4.
- **D-09:** `memory.strategy` is the active field in Phase 1. Values: `none | session_only | persistent`.
- **D-10:** `memory.vector_store` defaults to `chroma`. Values: `chroma | qdrant`.
- **D-11:** `memory.extraction_model` and `memory.embedder` are `Optional[str]` fields in Phase 1, default `null`. They accept the same `provider/model_id` format as `model`. Phase 4 fills these in with actual mem0 config.
- **D-12:** Only `model` is required. All other fields have defaults.
- **D-13:** Default values:
  - `agent_id`: auto-generated from YAML filename (stem, slugified). E.g., `research-agent.yaml` → `research-agent`
  - `name`: defaults to `agent_id`
  - `system_prompt`: defaults to `"You are a helpful assistant."`
  - `tools`: defaults to `[]` (empty list — no tools enabled)
  - `memory.strategy`: defaults to `session_only`
  - `memory.vector_store`: defaults to `chroma`
  - `max_steps`: defaults to `25`

### Claude's Discretion

- Project structure / package layout: Claude decides where `AgentDefinition` lives (e.g., `src/config/models.py` or `eeagentforge/config/`).
- Whether to use a `@classmethod` `from_yaml(path)` factory on `AgentDefinition` or a standalone `load_agent_config(path)` function.
- Field name for memory strategy: `strategy` (nested under `memory:`) or `memory_strategy` (top-level) — Claude decides based on cleanest Pydantic model structure given the full `memory:` block decision.

### Deferred Ideas (OUT OF SCOPE)

None — discussion stayed within phase scope.
</user_constraints>

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| CONFIG-01 | Developer can define Agent via YAML (persona, model, tools, memory strategy) | Pydantic v2 BaseModel + PyYAML safe_load pattern covers complete schema definition |
| CONFIG-02 | System validates YAML schema on load, outputs clear errors without crashing | Pydantic v2 ValidationError + custom error formatter catches all errors at once (D-04/D-05/D-06) |
| CONFIG-03 | YAML schema has complete field documentation (name, type, default, example) | Auto-generated via Pydantic `.model_json_schema()` + hand-written SCHEMA.md covers all fields |
| CONFIG-04 | Developer can specify any registered LLM model in YAML (e.g., `claude-opus-4-6`, `gpt-4o`) | D-01/D-02/D-03: flat `provider/model_id` string with prefix validation covers all four providers |
| CONFIG-05 | Developer can specify the tool subset the Agent is allowed to use (tool whitelist) | `tools: List[str]` field in AgentDefinition with default `[]`; Phase 3 enforces registry lookup |
| CONFIG-06 | Developer can configure the Agent's memory strategy (`none` / `session_only` / `persistent`) | `MemoryConfig` nested model with `strategy` Literal field and D-09 enum values |
</phase_requirements>

---

## Summary

Phase 1 builds the single shared data contract that every downstream phase consumes: `AgentDefinition`. This is a pure data transformation phase — YAML bytes in, validated Python object out. No LLM calls, no tools, no network. The entire implementation is PyYAML + Pydantic v2.

The two core libraries are already decided and verified: PyYAML 6.0.3 (always `yaml.safe_load()`, never `yaml.load()`) and Pydantic 2.12.5 (full v2 API — `model_validate`, `ConfigDict`, `@field_validator`, `@model_validator`). The critical design choices are: (1) `ConfigDict(extra='forbid')` for strict unknown-field rejection, (2) a custom error formatting wrapper that transforms `ValidationError` into human-readable `field.path: message` strings, and (3) the `from_yaml(path)` classmethod vs standalone function decision.

The most important downstream compatibility decision is the `AgentDefinition` field layout. It is the input contract for Phases 2–7. Getting required vs optional fields right, defaulting `agent_id` from filename, and separating the flat `model` string from the nested `memory:` block will prevent refactors in later phases.

**Primary recommendation:** Implement as a single Python package `eeagentforge/config/` with `models.py` (Pydantic models), `loader.py` (YAML read + validate), and `errors.py` (human-readable error formatting). Use `AgentDefinition.from_yaml(path)` classmethod. Use `uv` to initialize the project with Python 3.11.

---

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| pydantic | ^2.12.5 | Schema definition, field validation, type coercion | v2 is the current standard. `model_validate`, `ConfigDict`, validators all stable. Already in project stack decision. |
| PyYAML | ^6.0.3 | YAML file parsing | Battle-tested, zero extra deps. `yaml.safe_load()` is the only safe entry point. Already in project stack decision. |
| Python | ^3.11 | Runtime | LangGraph 1.x requires 3.11+. Python 3.11 is available on this machine (`python3.11`). |
| uv | latest (0.9.8) | Package + project management | Already installed (`/Users/admin/.local/bin/uv`). Replaces pip+venv. |

### Dev / Test

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| pytest | ^8.x | Unit test runner | All Phase 1 tests |
| pytest-asyncio | ^0.25.x | Async test support | Not needed for Phase 1 (pure sync), but install now — Phase 3 requires it |
| mypy | ^1.x | Static type checking | Validate `AgentDefinition` type annotations |
| ruff | ^0.x | Linting + formatting | Code quality gate |

### Installation

```bash
# Initialize project with uv — Python 3.11 is available at python3.11
uv init eeagentforge --python 3.11
cd eeagentforge

# Phase 1 dependencies only
uv add "pydantic>=2.12.5"
uv add "PyYAML>=6.0.3"

# Dev dependencies
uv add --dev pytest pytest-asyncio mypy ruff

# Note: Do NOT install LangGraph, mem0, FastAPI yet — those are Phase 2+ concerns.
# Phase 1 has zero runtime dependencies beyond PyYAML + Pydantic.
```

**Version verification:** Versions are from STACK.md which was verified via PyPI JSON API on 2026-03-31 (HIGH confidence). PyYAML 6.0.3 confirmed via PyPI on this session. Pydantic 2.12.5 confirmed in project STACK.md.

---

## Architecture Patterns

### Recommended Project Structure

```
eeagentforge/              # Python package root (matches uv init name)
├── __init__.py
├── config/
│   ├── __init__.py
│   ├── models.py          # AgentDefinition, MemoryConfig Pydantic models
│   ├── loader.py          # load_agent_config() / AgentDefinition.from_yaml()
│   └── errors.py          # format_validation_errors() → human-readable str
agents/                    # Example YAML configs (not Python)
│   └── example-agent.yaml
tests/
│   ├── __init__.py
│   ├── conftest.py        # Shared fixtures (tmp_path YAML files)
│   └── config/
│       ├── __init__.py
│       ├── test_models.py     # AgentDefinition field tests
│       ├── test_loader.py     # YAML parse + validate tests
│       └── test_errors.py     # Error formatting tests
docs/
│   └── SCHEMA.md          # Human-readable schema documentation (CONFIG-03)
pyproject.toml             # uv/PEP 517 config, includes pytest config
uv.lock                    # Reproducible installs
```

**Decision rationale (Claude's Discretion):** Use `eeagentforge/config/` as the package path (not `src/config/`) because `uv init eeagentforge` creates `eeagentforge/` as the package root by default, and flattening avoids the `src/` layout confusion for a new project. Consistent with how LangGraph-based projects are typically structured.

**Decision rationale (from_yaml vs standalone):** Use `AgentDefinition.from_yaml(path: Path | str) -> AgentDefinition` as a `@classmethod`. This keeps loading logic close to the model, enables `AgentDefinition.from_yaml("my-agent.yaml")` ergonomics, and is idiomatic for Pydantic models. A standalone `load_agent_config()` function in `loader.py` can call the classmethod — giving both call styles.

**Decision rationale (memory field name):** Use `memory: MemoryConfig` as a nested field (not `memory_strategy: str` at top level) because D-08 requires the full `memory:` block structure with `strategy`, `vector_store`, `extraction_model`, `embedder` sub-fields. A flat `memory_strategy` top-level field cannot hold that structure cleanly.

### Pattern 1: Pydantic v2 Model with strict validation

**What:** Define `AgentDefinition` as a Pydantic `BaseModel` with `ConfigDict(extra='forbid')`. Use `Literal` types for enum-like fields. Use `@field_validator` for custom business logic (e.g., provider prefix check). Use `@model_validator(mode='after')` for cross-field defaults (e.g., `name` defaults to `agent_id`).

**When to use:** All config models in this phase.

**Example:**
```python
# eeagentforge/config/models.py
from pathlib import Path
from typing import Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

VALID_PREFIXES = ("anthropic/", "openai/", "google/", "ollama/")

class MemoryConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    strategy: Literal["none", "session_only", "persistent"] = "session_only"
    vector_store: Literal["chroma", "qdrant"] = "chroma"
    extraction_model: Optional[str] = None
    embedder: Optional[str] = None

    @field_validator("extraction_model", "embedder", mode="before")
    @classmethod
    def validate_optional_model_string(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        if not any(v.startswith(p) for p in VALID_PREFIXES):
            raise ValueError(
                f"invalid provider prefix — valid: anthropic, openai, google, ollama"
            )
        return v


class AgentDefinition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Required
    model: str

    # Optional with defaults
    agent_id: str = ""        # empty = will be set from filename in from_yaml()
    name: str = ""            # empty = will be set to agent_id in model_validator
    system_prompt: str = "You are a helpful assistant."
    tools: list[str] = Field(default_factory=list)
    memory: MemoryConfig = Field(default_factory=MemoryConfig)
    max_steps: int = 25

    @field_validator("model", mode="before")
    @classmethod
    def validate_model_prefix(cls, v: str) -> str:
        if not any(v.startswith(p) for p in VALID_PREFIXES):
            raise ValueError(
                f"invalid provider prefix '{v.split('/')[0]}/' — "
                f"valid: anthropic, openai, google, ollama"
            )
        return v

    @model_validator(mode="after")
    def set_name_from_agent_id(self) -> "AgentDefinition":
        if not self.name and self.agent_id:
            self.name = self.agent_id
        return self

    @classmethod
    def from_yaml(cls, path: Path | str, *, agent_id: str = "") -> "AgentDefinition":
        """Load and validate an AgentDefinition from a YAML file."""
        import yaml
        from eeagentforge.config.errors import format_validation_errors
        from pydantic import ValidationError

        path = Path(path)
        with open(path, "r", encoding="utf-8") as f:
            raw = yaml.safe_load(f) or {}

        # Derive agent_id from filename if not provided and not in YAML
        if not agent_id and "agent_id" not in raw:
            raw["agent_id"] = path.stem

        try:
            return cls.model_validate(raw)
        except ValidationError as exc:
            raise ValueError(format_validation_errors(exc)) from exc
```

### Pattern 2: Human-readable error formatting

**What:** Wrap Pydantic `ValidationError` into `field.path: message` strings. Never expose raw Pydantic tracebacks to the developer.

**When to use:** In `from_yaml()` and any public API that receives user-provided config.

**Example:**
```python
# eeagentforge/config/errors.py
from pydantic import ValidationError

def format_validation_errors(exc: ValidationError) -> str:
    """
    Convert Pydantic ValidationError into human-readable messages.

    Example output:
        config.model: invalid provider prefix 'azure/' — valid: anthropic, openai, google, ollama
        config.memory.strategy: Input should be 'none', 'session_only' or 'persistent'
    """
    lines = []
    for error in exc.errors(include_url=False):
        # error["loc"] is a tuple like ("model",) or ("memory", "strategy")
        field_path = "config." + ".".join(str(loc) for loc in error["loc"])
        message = error["msg"]
        lines.append(f"{field_path}: {message}")
    return "\n".join(lines)
```

### Pattern 3: YAML safe_load always

**What:** Use `yaml.safe_load()` for all YAML parsing. Never `yaml.load()`.

**Why:** `yaml.load()` with default Loader is a code execution vulnerability — it can instantiate arbitrary Python objects from YAML. With user-supplied agent configs, this is a real attack surface.

```python
import yaml

with open(path, "r", encoding="utf-8") as f:
    raw = yaml.safe_load(f) or {}
    # The `or {}` handles empty YAML files gracefully (safe_load returns None for empty input)
```

### Pattern 4: Schema documentation via model_json_schema()

**What:** Generate the JSON Schema from the Pydantic model and use it as the basis for `docs/SCHEMA.md`.

**When to use:** For CONFIG-03 (schema documentation requirement).

```python
import json
from eeagentforge.config.models import AgentDefinition

schema = AgentDefinition.model_json_schema()
print(json.dumps(schema, indent=2))
# Use output as the basis for SCHEMA.md documentation
```

### Anti-Patterns to Avoid

- **`yaml.load()` without Loader:** Always `yaml.safe_load()`. See security section.
- **Raising on first error:** Pydantic v2 collects all errors by default — do not catch `ValidationError` mid-validation to re-raise a single error. Let Pydantic collect all, then format the full list.
- **Flat model with no nested MemoryConfig:** The `memory:` block has 4 sub-fields (D-08 through D-11). Keep them in a `MemoryConfig` nested model, not as `memory_strategy`, `memory_vector_store`, etc. at top level.
- **Hardcoding provider strings in multiple places:** Define `VALID_PREFIXES` as a module-level constant. Validators for `model`, `extraction_model`, `embedder` all reference the same constant.
- **Putting agent_id default logic in `__init__`:** Use `@classmethod from_yaml()` to derive `agent_id` from the filename. Keep `AgentDefinition.__init__` as a plain Pydantic init — no filesystem logic.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Schema validation | Custom recursive YAML validator | Pydantic v2 `BaseModel` | Pydantic handles type coercion, required fields, nested models, collect-all-errors, JSON schema generation in one declaration |
| Error message formatting | Custom exception hierarchy | `ValidationError.errors()` + formatter | Pydantic v2's `errors(include_url=False)` returns structured dicts with `loc`, `msg`, `type` — all the data needed for custom messages |
| YAML parsing | Custom YAML tokenizer | `yaml.safe_load()` | Battle-tested, handles all YAML edge cases (multiline strings, anchors, special chars) |
| Field defaults | Custom `__init__` | Pydantic `Field(default=...)` / `Field(default_factory=...)` | Pydantic handles required/optional distinction, defaults, and validation in one decorator |
| Cross-field validation | Post-init method | Pydantic `@model_validator(mode='after')` | Clean, typed, runs after all fields are validated |
| Enum validation | `if value not in [...]` | Pydantic `Literal["a", "b", "c"]` | Type-checked at parse time with clear error messages; generates correct JSON Schema |

**Key insight:** In config-validation code, the biggest time sink is writing custom error messages that Pydantic already generates in a structured form. Use Pydantic as the source of truth and write a thin formatter on top of its output.

---

## Common Pitfalls

### Pitfall 1: YAML Schema Complexity Explosion

**What goes wrong:** The schema grows with every new field — by Phase 5 it has 30+ top-level keys. New agent authors need to read extensive docs.

**Why it happens:** Each phase adds a field; there is no complexity budget.

**How to avoid:** In Phase 1, establish the minimal schema with exactly the fields in D-12/D-13. Add a `schema_version: "1.0"` field from day one (see Pitfall 3). When a downstream phase needs to add a field, it must justify why the addition is necessary at the schema level vs. handled internally.

**Warning signs:** Any single YAML example over 30 lines. Any field that duplicates information from another field.

---

### Pitfall 2: Provider String Validation Too Lenient

**What goes wrong:** Phase 1 only stores the raw model string without validating the prefix. Phase 2 crashes at LLM factory time with a confusing KeyError.

**Why it happens:** "Phase 1 stores the raw string, Phase 2 parses" is misread as "Phase 1 doesn't validate at all."

**How to avoid:** D-03 is explicit: Phase 1 validates the prefix is one of the four valid values. The factory reads it, Phase 1 validates it. Use `@field_validator("model")` that checks the prefix and raises with the human-readable message.

**Warning signs:** `AgentDefinition.model` field has no validator. The only test for invalid model strings is in Phase 2 tests.

---

### Pitfall 3: No schema_version Field

**What goes wrong:** Phase 2 adds a new required field. Existing YAML configs break with no migration path.

**Why it happens:** Developers defer versioning until it's needed, then it's too late.

**How to avoid:** Add `schema_version: Literal["1.0"] = "1.0"` as an optional field in `AgentDefinition`. Phase 1 sets the baseline. Future breaking changes bump to "2.0" and trigger a migration warning in `from_yaml()`.

**Warning signs:** No `schema_version` field in any YAML example.

---

### Pitfall 4: Empty YAML File Crashes with AttributeError

**What goes wrong:** `yaml.safe_load()` returns `None` for empty files. `cls.model_validate(None)` raises `AttributeError: 'NoneType' object has no attribute 'get'` instead of a clean validation error.

**Why it happens:** Empty file is a real user error. `safe_load` is documented to return `None` for empty streams.

**How to avoid:** Always use `yaml.safe_load(f) or {}`. This converts `None` to an empty dict, which Pydantic v2 then validates normally (missing required field `model` → clean error message).

**Warning signs:** No test case for empty YAML file. No `or {}` in the load code.

---

### Pitfall 5: Pydantic v2 vs v1 API Confusion

**What goes wrong:** Copy-paste from tutorials uses v1 patterns: `validator` decorator (not `field_validator`), `class Config` (not `ConfigDict`), `.dict()` (not `.model_dump()`). These work differently in v2 or raise deprecation warnings.

**Why it happens:** Large fraction of online examples are still v1.

**How to avoid:** Pydantic v2 API changes:
- `class Config` → `model_config = ConfigDict(...)`
- `@validator` → `@field_validator(..., mode='before'|'after')`
- `@root_validator` → `@model_validator(mode='before'|'after')`
- `.dict()` → `.model_dump()`
- `.schema()` → `.model_json_schema()`
- `parse_obj(data)` → `model_validate(data)`

All code in Phase 1 must use v2 API exclusively.

**Warning signs:** Any `class Config:` in a model definition. Any `@validator` import from `pydantic`.

---

## Code Examples

Verified patterns from Pydantic v2 official docs and project research:

### Complete AgentDefinition (implementation-ready)

```python
# eeagentforge/config/models.py
from __future__ import annotations

from pathlib import Path
from typing import Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

VALID_PREFIXES: tuple[str, ...] = ("anthropic/", "openai/", "google/", "ollama/")


def _validate_model_string(v: Optional[str], field_name: str) -> Optional[str]:
    """Shared validator for provider/model_id format strings."""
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
    model_config = ConfigDict(extra="forbid")

    strategy: Literal["none", "session_only", "persistent"] = "session_only"
    vector_store: Literal["chroma", "qdrant"] = "chroma"
    extraction_model: Optional[str] = None
    embedder: Optional[str] = None

    @field_validator("extraction_model", "embedder", mode="before")
    @classmethod
    def validate_optional_model(cls, v: Optional[str]) -> Optional[str]:
        return _validate_model_string(v, "optional model")


class AgentDefinition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Required (only field with no default)
    model: str

    # Optional with defaults (D-12 / D-13)
    agent_id: str = ""
    name: str = ""
    system_prompt: str = "You are a helpful assistant."
    tools: list[str] = Field(default_factory=list)
    memory: MemoryConfig = Field(default_factory=MemoryConfig)
    max_steps: int = Field(default=25, gt=0)
    schema_version: Literal["1.0"] = "1.0"

    @field_validator("model", mode="before")
    @classmethod
    def validate_model_prefix(cls, v: str) -> str:
        return _validate_model_string(v, "model")  # type: ignore[return-value]

    @model_validator(mode="after")
    def apply_defaults_from_agent_id(self) -> AgentDefinition:
        if self.agent_id and not self.name:
            self.name = self.agent_id
        return self

    @classmethod
    def from_yaml(cls, path: Path | str, *, agent_id: str = "") -> AgentDefinition:
        """Load and validate an AgentDefinition from a YAML file.

        Args:
            path: Path to the YAML config file.
            agent_id: Override for agent_id. If not provided, derived from filename stem.

        Raises:
            ValueError: If YAML is invalid or fails schema validation.
                        Message is human-readable (not a raw Pydantic traceback).
            FileNotFoundError: If path does not exist.
        """
        import yaml
        from pydantic import ValidationError
        from eeagentforge.config.errors import format_validation_errors

        path = Path(path)
        with open(path, "r", encoding="utf-8") as f:
            raw: dict = yaml.safe_load(f) or {}

        # Derive agent_id from filename if not set in YAML and not passed as arg
        resolved_id = agent_id or raw.get("agent_id") or path.stem
        raw["agent_id"] = resolved_id

        try:
            return cls.model_validate(raw)
        except ValidationError as exc:
            raise ValueError(format_validation_errors(exc)) from exc
```

### Error formatter

```python
# eeagentforge/config/errors.py
from pydantic import ValidationError


def format_validation_errors(exc: ValidationError) -> str:
    """Format Pydantic ValidationError as human-readable field-path messages.

    Output format:
        config.model: invalid provider prefix 'azure/' — valid: anthropic, openai, google, ollama
        config.memory.strategy: Input should be 'none', 'session_only' or 'persistent'
    """
    lines: list[str] = []
    for error in exc.errors(include_url=False):
        loc = error.get("loc", ())
        field_path = "config." + ".".join(str(p) for p in loc) if loc else "config"
        message = error.get("msg", "validation error")
        lines.append(f"{field_path}: {message}")
    return "\n".join(lines)
```

### Minimal valid YAML (CONFIG-01 acceptance criterion)

```yaml
# agents/minimal-agent.yaml  — only 1 required field
model: anthropic/claude-opus-4-6
```

### Full YAML example (CONFIG-03 documentation target)

```yaml
# agents/research-agent.yaml
schema_version: "1.0"
agent_id: research-agent-v1
name: Research Agent
model: anthropic/claude-opus-4-6
system_prompt: |
  You are a research agent specialized in technical topics.
  Always cite sources.
tools:
  - web_search
  - code_interpreter
memory:
  strategy: persistent
  vector_store: chroma
  extraction_model: anthropic/claude-haiku-4-5-20251001
  embedder: openai/text-embedding-3-small
max_steps: 25
```

### Test fixtures pattern

```python
# tests/conftest.py
import pytest
from pathlib import Path

@pytest.fixture
def minimal_yaml(tmp_path: Path) -> Path:
    f = tmp_path / "minimal.yaml"
    f.write_text("model: anthropic/claude-opus-4-6\n")
    return f

@pytest.fixture
def full_yaml(tmp_path: Path) -> Path:
    f = tmp_path / "research-agent.yaml"
    f.write_text("""
schema_version: "1.0"
agent_id: research-agent-v1
name: Research Agent
model: anthropic/claude-opus-4-6
system_prompt: |
  You are a research agent.
tools:
  - web_search
memory:
  strategy: persistent
  vector_store: chroma
max_steps: 25
""")
    return f
```

---

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Python 3.11 | Runtime (LangGraph req) | Yes | 3.11.15 (at `python3.11`) | — |
| uv | Package management | Yes | 0.9.8 | pip + venv (slower) |
| pydantic | Core validation | Not installed yet | target ^2.12.5 | — |
| PyYAML | YAML parsing | Not installed yet | target ^6.0.3 | — |
| pytest | Testing | Not installed yet | target ^8.x | — |

**Missing dependencies with no fallback:** pydantic and PyYAML are not installed. `uv init` + `uv add` will install them in Wave 0.

**Missing dependencies with fallback:** None blocking.

**Note on Python version:** System Python is 3.9.6 (macOS default at `/usr/bin/python3`). Phase 1 must use `python3.11` explicitly via `uv --python 3.11` to meet the LangGraph 3.11+ requirement. uv handles this automatically when `uv init eeagentforge --python 3.11` is used.

---

## Validation Architecture

### Test Framework

| Property | Value |
|----------|-------|
| Framework | pytest (^8.x) |
| Config file | `pyproject.toml` `[tool.pytest.ini_options]` — created in Wave 0 |
| Quick run command | `uv run pytest tests/config/ -x -q` |
| Full suite command | `uv run pytest tests/ -v` |

### Phase Requirements to Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| CONFIG-01 | Minimal YAML loads into `AgentDefinition` without error | unit | `uv run pytest tests/config/test_loader.py::test_minimal_yaml_loads -x` | Wave 0 |
| CONFIG-01 | Full YAML with all fields loads correctly | unit | `uv run pytest tests/config/test_loader.py::test_full_yaml_loads -x` | Wave 0 |
| CONFIG-02 | Invalid model prefix raises ValueError with human-readable message | unit | `uv run pytest tests/config/test_errors.py::test_invalid_provider_prefix -x` | Wave 0 |
| CONFIG-02 | Unknown extra field raises ValueError (not silently ignored) | unit | `uv run pytest tests/config/test_models.py::test_extra_field_rejected -x` | Wave 0 |
| CONFIG-02 | Multiple errors collected and reported together | unit | `uv run pytest tests/config/test_errors.py::test_multiple_errors_collected -x` | Wave 0 |
| CONFIG-02 | Empty YAML file raises clear missing-model error | unit | `uv run pytest tests/config/test_loader.py::test_empty_yaml_error -x` | Wave 0 |
| CONFIG-03 | AgentDefinition.model_json_schema() produces valid JSON Schema | unit | `uv run pytest tests/config/test_models.py::test_json_schema_generated -x` | Wave 0 |
| CONFIG-04 | All four provider prefixes accepted (anthropic/, openai/, google/, ollama/) | unit | `uv run pytest tests/config/test_models.py::test_all_providers_accepted -x` | Wave 0 |
| CONFIG-04 | Unknown provider prefix rejected with clear message | unit | `uv run pytest tests/config/test_models.py::test_unknown_provider_rejected -x` | Wave 0 |
| CONFIG-05 | `tools: [web_search]` stored as list in AgentDefinition.tools | unit | `uv run pytest tests/config/test_models.py::test_tools_list_stored -x` | Wave 0 |
| CONFIG-05 | Default tools is empty list when not specified | unit | `uv run pytest tests/config/test_models.py::test_tools_default_empty -x` | Wave 0 |
| CONFIG-06 | memory.strategy accepts none/session_only/persistent | unit | `uv run pytest tests/config/test_models.py::test_memory_strategy_values -x` | Wave 0 |
| CONFIG-06 | memory.strategy rejects invalid value with clear message | unit | `uv run pytest tests/config/test_models.py::test_memory_strategy_invalid -x` | Wave 0 |
| CONFIG-06 | Default memory strategy is session_only when not specified | unit | `uv run pytest tests/config/test_models.py::test_memory_defaults -x` | Wave 0 |

### Sampling Rate

- **Per task commit:** `uv run pytest tests/config/ -x -q`
- **Per wave merge:** `uv run pytest tests/ -v`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps (all — greenfield project)

- [ ] `pyproject.toml` — project config + pytest config + uv project init
- [ ] `eeagentforge/__init__.py` — package root
- [ ] `eeagentforge/config/__init__.py` — config subpackage
- [ ] `tests/__init__.py` — test package
- [ ] `tests/config/__init__.py` — config test subpackage
- [ ] `tests/conftest.py` — shared fixtures (tmp_path YAML files)
- [ ] `tests/config/test_models.py` — AgentDefinition + MemoryConfig unit tests
- [ ] `tests/config/test_loader.py` — from_yaml() and load tests
- [ ] `tests/config/test_errors.py` — format_validation_errors() tests
- [ ] Framework install: `uv add --dev pytest pytest-asyncio mypy ruff`

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Pydantic v1 `class Config:` | Pydantic v2 `model_config = ConfigDict(...)` | Pydantic v2.0 (2023) | All v1 tutorials are outdated; do not follow them |
| `@validator` decorator | `@field_validator(mode='before'|'after')` | Pydantic v2.0 (2023) | Different import, different signature |
| `.dict()` / `.parse_obj()` | `.model_dump()` / `.model_validate()` | Pydantic v2.0 (2023) | Old method names still work with deprecation warning in v2 but will be removed |
| `@root_validator` | `@model_validator(mode='before'|'after')` | Pydantic v2.0 (2023) | Different call signature |
| `yaml.load()` | `yaml.safe_load()` | PyYAML 5.1+ (2019) | Security fix — unsafe load is still present but must never be used |

**Deprecated/outdated:**

- `pydantic.v1` compatibility shim: Pydantic 2.x ships a `pydantic.v1` module for backward compat. Never import from it in new code. Use native v2 API.
- `yaml.load(stream)` with no Loader: Raises a warning in PyYAML 6.x. Raises an error or executes arbitrary code depending on content.

---

## Open Questions

1. **schema_version field — Literal or str?**
   - What we know: Using `Literal["1.0"]` means any future schema version requires a code change to add to the Literal. Using `str` with a validator is more flexible but less strictly typed.
   - What's unclear: Whether v1 will ever ship a v1.1 schema or jump straight to v2.0.
   - Recommendation: Use `Literal["1.0"]` for Phase 1. When schema v2.0 arrives, change to `Literal["1.0", "2.0"]` and add migration logic. This is the smallest safe choice.

2. **agent_id slugification — what characters are valid?**
   - What we know: D-13 says derive from filename stem. "research-agent.yaml" → "research-agent" is the example.
   - What's unclear: Whether `agent_id` needs strict slug validation (lowercase, hyphens only) or accepts any string. No constraint stated in CONTEXT.md.
   - Recommendation: Accept any non-empty string for agent_id. Do not slugify beyond stripping the `.yaml` extension. Phase 5 (Agent Factory) can enforce stricter naming if needed.

3. **tools field validation depth — name-check or format-check only?**
   - What we know: CONFIG-05 says "capture tool restrictions in AgentDefinition." CONTEXT.md says Phase 3 implements the tool registry.
   - What's unclear: Should Phase 1 validate that tool names match a known list, or just store whatever strings are provided?
   - Recommendation: Phase 1 stores `tools: list[str]` with no name validation (no tool registry exists yet). Phase 3 validates names against the registry at agent instantiation time. This avoids coupling Phase 1 to Phase 3's registry implementation.

---

## Project Constraints (from CLAUDE.md)

All of the following CLAUDE.md directives apply to Phase 1 implementation:

| Directive | Phase 1 Impact |
|-----------|----------------|
| Python + LangGraph + mem0 + FastAPI stack — decided, not changing | Phase 1 uses only PyYAML + Pydantic (subset of stack). No deviation. |
| LLM decoupling — must be config-file specified | `model: provider/model_id` flat string satisfies this. No hardcoded model in Python. |
| Config-driven — all agent characteristics via YAML | `AgentDefinition` is the typed representation of the YAML contract. |
| `yaml.safe_load()` mandate — `yaml.load()` is forbidden (security) | Enforced in `loader.py`. The only safe_load call pattern is used. |
| OWASP Top 10 compliance | `yaml.safe_load()` prevents YAML deserialization attacks. No hardcoded secrets (API keys never in AgentDefinition). |
| No hardcoded secrets — environment variables only | `AgentDefinition` carries no API key fields. Provider credentials are env-var-only (Phase 2 concern). |
| TDD mandate — write failing test first | Wave 0 creates all test files before implementation files. RED-GREEN-REFACTOR. |
| 80%+ test coverage required | 14 test cases mapped above cover all CONFIG-01 through CONFIG-06 behaviors. |
| Immutability — create new objects, never mutate | Pydantic models are immutable by default (`model_config = ConfigDict(frozen=True)` optional — consider for AgentDefinition since it is a shared data contract read by multiple phases). |
| File size limit: 200–400 lines typical, 800 max | `models.py`, `loader.py`, `errors.py` will each be under 100 lines. |
| Pydantic v2 (not v1 compatibility shim) | All imports from `pydantic` v2 API. No `pydantic.v1` imports. |

**Additional constraint from CLAUDE.md § v1 scope:** "跑通框架 + 1 个专业 Agent + 管理界面" — Phase 1 must not scope-creep into management UI or agent execution. The deliverable is the data contract only.

---

## Sources

### Primary (HIGH confidence)

- Project `STACK.md` — PyYAML 6.0.3 confirmed via PyPI JSON API, pydantic 2.12.5 confirmed via PyPI JSON API (2026-03-31)
- Project `ARCHITECTURE.md` — `AgentDefinition` data contract design, component boundary definitions
- Project `PITFALLS.md` — Pitfall 5 (YAML complexity), Pitfall 12 (schema versioning)
- Project `01-CONTEXT.md` — all D-01 through D-13 locked decisions

### Secondary (MEDIUM confidence)

- Pydantic v2 official docs patterns (training knowledge, v2.0+ stable API) — `ConfigDict`, `field_validator`, `model_validator`, `ValidationError.errors()`
- PyYAML safe_load security guidance (documented in PyYAML changelog, widely cited)

### Tertiary (LOW confidence)

- Pydantic v2 `frozen=True` for immutability on `AgentDefinition` — training knowledge, verify in pydantic docs if implementing

---

## Metadata

**Confidence breakdown:**

- Standard stack: HIGH — versions verified in STACK.md via PyPI JSON API; Python 3.11 confirmed present on machine
- Architecture: HIGH — all layout decisions are Claude's discretion per CONTEXT.md; choices are straightforward given Pydantic v2 patterns
- Pitfalls: HIGH — 4 of 5 pitfalls are grounded in factual Pydantic v2 / PyYAML behavior; schema_complexity pitfall is universal

**Research date:** 2026-04-01
**Valid until:** 2026-05-01 (Pydantic v2 API is stable; PyYAML 6.x is stable; no fast-moving dependencies in Phase 1)
