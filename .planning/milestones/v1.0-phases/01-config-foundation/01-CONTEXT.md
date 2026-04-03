# Phase 1: Config Foundation - Context

**Gathered:** 2026-04-01
**Status:** Ready for planning

<domain>
## Phase Boundary

Build the `AgentDefinition` Pydantic data contract and YAML validation layer.
A developer writes a YAML file — the system parses it, validates it, and returns
a typed `AgentDefinition` object. No agent execution, no LLM calls, no tools.
This contract is the input to every downstream component in Phases 2–7.

**In scope:** YAML parsing, Pydantic model definition, validation error reporting, schema docs.
**Out of scope:** LLM execution, tool registry, memory implementation, API endpoints.

</domain>

<decisions>
## Implementation Decisions

### Model Field Format
- **D-01:** Model is a single flat string with provider prefix: `model: anthropic/claude-opus-4-6`
- **D-02:** Provider is parsed from the string prefix (e.g., `anthropic/`, `openai/`, `ollama/`). The factory (Phase 2) handles parsing — Phase 1 stores the raw string.
- **D-03:** Valid prefixes for v1: `anthropic/`, `openai/`, `google/`, `ollama/`. Phase 1 validates the prefix is one of these.

### Validation Behavior
- **D-04:** Collect ALL validation errors before reporting — never fail on first error.
- **D-05:** Use Pydantic v2's default validation behavior (returns all field errors together).
- **D-06:** Format errors as human-readable messages pointing to the YAML field path, not raw Pydantic tracebacks. Example: `config.model: invalid provider prefix 'azure/' — valid: anthropic, openai, google, ollama`
- **D-07:** Unknown/extra YAML fields: **strict rejection** — extra fields raise a validation error (Pydantic `model_config = ConfigDict(extra='forbid')`). Prevents silent misconfiguration bugs.

### Memory Config Structure (Phase 1 schema, Phase 4 implementation)
- **D-08:** Phase 1 builds the full `memory:` block structure. Phase 4 adds the mem0 implementation — no schema changes needed at Phase 4.
- **D-09:** `memory.strategy` is the active field in Phase 1. Values: `none | session_only | persistent`.
- **D-10:** `memory.vector_store` defaults to `chroma`. Values: `chroma | qdrant`.
- **D-11:** `memory.extraction_model` and `memory.embedder` are Optional[str] fields in Phase 1, default `null`. They accept the same `provider/model_id` format as `model`. Phase 4 fills these in with actual mem0 config.

### Required vs. Optional Fields
- **D-12:** Only `model` is required. All other fields have defaults.
- **D-13:** Default values:
  - `agent_id`: auto-generated from YAML filename (stem, slugified). E.g., `research-agent.yaml` → `research-agent`
  - `name`: defaults to `agent_id`
  - `system_prompt`: defaults to `"You are a helpful assistant."`
  - `tools`: defaults to `[]` (empty list — no tools enabled)
  - `memory.strategy`: defaults to `session_only`
  - `memory.vector_store`: defaults to `chroma`
  - `max_steps`: defaults to `25` (configurable, Phase 3 enforces at runtime)

### Claude's Discretion
- Project structure / package layout: Claude decides where `AgentDefinition` lives (e.g., `src/config/models.py` or `eeagentforge/config/`).
- Whether to use a `@classmethod` `from_yaml(path)` factory on `AgentDefinition` or a standalone `load_agent_config(path)` function.
- Field name for memory strategy: `strategy` (nested under `memory:`) or `memory_strategy` (top-level) — Claude decides based on cleanest Pydantic model structure given the full `memory:` block decision.

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Requirements
- `.planning/REQUIREMENTS.md` §CONFIG-01–06 — All Phase 1 requirements with acceptance criteria

### Technology Stack
- `.planning/research/STACK.md` §Configuration System — PyYAML + Pydantic v2 usage, `yaml.safe_load()` mandate, YAML config design contract (use as reference for field structure)
- `.planning/research/STACK.md` §What NOT to Use — `yaml.load()` is explicitly forbidden (security vulnerability)

### Architecture
- `.planning/research/ARCHITECTURE.md` — `BaseChatModel` abstraction boundary; `AgentDefinition` is the input to the LLM factory (Phase 2)
- `.planning/research/PITFALLS.md` — Common mistakes to avoid, including provider leakage and AgentState god object

### Roadmap
- `.planning/ROADMAP.md` §Phase 1 — Success criteria (5 items) that define "done" for this phase

No external specs or ADRs exist beyond the planning docs above.

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- None — this is a greenfield project. No existing components, hooks, or utilities.

### Established Patterns
- None yet — Phase 1 establishes the first patterns. Key patterns to establish:
  - Pydantic v2 `BaseModel` with `ConfigDict(extra='forbid')` for strict validation
  - `yaml.safe_load()` always (never `yaml.load()`)
  - Human-readable error formatting wrapper around Pydantic `ValidationError`

### Integration Points
- `AgentDefinition` is consumed by Phase 2 (LLM factory reads `model` field)
- `AgentDefinition` is consumed by Phase 3 (runtime reads `tools`, `max_steps`, `system_prompt`)
- `AgentDefinition` is consumed by Phase 4 (memory layer reads `memory.*` fields)
- `AgentDefinition` is consumed by Phase 5 (factory reads everything)

</code_context>

<specifics>
## Specific Ideas

**Minimal YAML example (1 required field):**
```yaml
model: anthropic/claude-opus-4-6
```

**Typical YAML example:**
```yaml
agent_id: research-agent-v1
name: Research Agent
model: anthropic/claude-opus-4-6
system_prompt: |
  You are a research agent specialized in technical topics.
tools:
  - web_search
memory:
  strategy: persistent
```

**Full YAML example (all fields):**
```yaml
agent_id: research-agent-v1
name: Research Agent
model: anthropic/claude-opus-4-6
system_prompt: |
  You are a research agent specialized in technical topics.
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

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope.

</deferred>

---

*Phase: 01-config-foundation*
*Context gathered: 2026-04-01*
