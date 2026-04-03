# Phase 3: Core Agent Runtime - Context

**Gathered:** 2026-04-01
**Status:** Ready for planning

<domain>
## Phase Boundary

Wire the LangGraph ReAct loop, ToolRegistry, and step-budget termination against the proven
`get_llm()` factory from Phase 2. An agent loaded from YAML can reason, call tools, observe
results, and terminate safely when `max_steps` is reached.

**In scope:** LangGraph StateGraph (reason_node + tool_node), ToolRegistry with decorator API,
StepLog structured logging, max_steps enforcement, tool error isolation, async execution surface.

**Out of scope:** mem0 memory integration (Phase 4), Agent Factory abstraction (Phase 5),
FastAPI endpoints (Phase 6), Gemini/Ollama providers (Phase 7).

</domain>

<decisions>
## Implementation Decisions

### Graph Construction
- **D-01:** Use **hand-rolled `StateGraph`** with custom `reason_node` and `tool_node` — NOT `create_react_agent` prebuilt.
- **D-02:** `reason_node` contains: LLM call, max_steps check, step counter increment, StepLog construction.
- **D-03:** `tool_node` contains: tool dispatch, exception catching, error-as-observation conversion.
- **D-04:** Rationale: Phase 4 memory injection is a few lines in `reason_node`; with `create_react_agent` it would require an external message modifier. Custom nodes also make RUNTIME-05 logging straightforward without callbacks.

### Tool Registry Interface
- **D-05:** Developer registers tools via **function decorator**: `@registry.tool(name="web_search", description="...")`
- **D-06:** Schema is auto-inferred from the function's type annotations (via Pydantic or `inspect`). No separate schema class required for simple tools.
- **D-07:** `ToolRegistry` maintains a `dict[str, callable]` internally and produces LangChain-compatible `BaseTool` objects for the LangGraph `ToolNode` (or manual dispatch in `tool_node`).
- **D-08:** `AgentDefinition.tools` whitelist is enforced at graph construction time: only tools whose names appear in the whitelist are bound to that agent's graph. Unrecognized tool names in YAML raise `ValueError` at startup.
- **D-09:** **Tool errors are returned as observation strings**, not propagated as exceptions. The `tool_node` wraps every tool call in `try/except` and returns `f"error: {exc}"` as the observation. The agent sees this as a normal observation and can reason about it (RUNTIME-03).

### Execution Interface
- **D-10:** Runtime is **async-first**. The single public method is `arun(messages: list) -> tuple[str, list[StepLog]]`.
- **D-11:** No sync `run()` wrapper is provided. Callers use `asyncio.run(agent.arun(...))` in scripts; Phase 6 FastAPI uses `await agent.arun(...)` directly.
- **D-12:** Rationale: Phase 6 requires async for SSE streaming; designing sync-first would require wrapping at Phase 6 that introduces thread-lock risks under concurrent load.

### Execution Log (StepLog)
- **D-13:** Every ReAct step produces one `StepLog` dataclass with **8 fields**:
  - `step: int` — 1-indexed step number
  - `reasoning: str` — LLM output text for this step
  - `tool_name: str | None` — name of tool called (None if final answer step)
  - `tool_input: dict | None` — parsed tool arguments
  - `observation: str | None` — tool result or error string
  - `timestamp: datetime` — UTC timestamp when step completed
  - `token_count: int | None` — tokens consumed in this step (from LLM response metadata, None if unavailable)
  - `duration_ms: float` — wall-clock milliseconds for the step
- **D-14:** `arun()` returns `(final_answer: str, logs: list[StepLog])`. Callers decide what to do with logs (print, store, stream via SSE).

### Step Budget (max_steps)
- **D-15:** `max_steps` is read from `AgentDefinition.max_steps` (default 25, set in YAML).
- **D-16:** Enforcement is inside `reason_node`: if `state["steps"] >= max_steps`, the node returns a partial result message instead of calling the LLM again and sets a termination flag.
- **D-17:** The partial result message indicates forced termination: `"[max_steps reached] Partial result: ..."`.

### Built-in Tools (TOOLS-02)
- **D-18:** Phase 3 ships **2 built-in tools** registered in the default `ToolRegistry`:
  - `echo` — returns its input unchanged (useful for testing the tool call path without external dependencies)
  - `calculator` — evaluates basic arithmetic expressions (no network calls, deterministic)
- **D-19:** Both built-in tools use the decorator API internally, same as user-defined tools.

### Claude's Discretion
- `AgentState` TypedDict field set (beyond `messages` and `steps` — Claude decides what else is needed)
- Whether `ToolRegistry` is a singleton or instantiated per-agent
- Internal LangGraph `MessagesState` vs custom TypedDict for state definition
- Test mock strategy for LangGraph nodes (patch LLM `_generate`, mock tool execution, or both)

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Phase Contracts (Inputs to Phase 3)
- `.planning/phases/01-config-foundation/01-CONTEXT.md` — `AgentDefinition` structure; `tools` whitelist field, `max_steps` field, `system_prompt` field
- `.planning/phases/02-llm-provider-abstraction/02-CONTEXT.md` — `get_llm(definition) -> BaseChatModel` factory contract; mock/stub test pattern
- `eeagentforge/eeagentforge/config/models.py` — Current `AgentDefinition` implementation (authoritative source for field names and types)
- `eeagentforge/eeagentforge/providers/registry.py` — `get_llm()` public API entry point

### Requirements
- `.planning/REQUIREMENTS.md` §RUNTIME-01–05 — Runtime acceptance criteria
- `.planning/REQUIREMENTS.md` §TOOLS-01–03 — ToolRegistry acceptance criteria

### Technology Stack
- `.planning/research/STACK.md` §Core Orchestration — LangGraph 1.x API: `StateGraph`, `ainvoke`, `astream_events`, `recursion_limit`; note LangGraph is NOT yet in pyproject.toml — Phase 3 adds it
- `.planning/research/STACK.md` §What NOT to Use — `AgentExecutor` (legacy), `ConversationBufferMemory` (legacy)
- `.planning/research/PITFALLS.md` — `AgentState` god-object warning (hard cap at 12 fields); provider leakage anti-pattern

### Architecture
- `.planning/research/ARCHITECTURE.md` — Module layout for `runtime/` and `tools/`; `AgentState` design guidelines

### Roadmap
- `.planning/ROADMAP.md` §Phase 3 — 5 success criteria defining "done"

No external specs beyond planning docs above.

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `eeagentforge/eeagentforge/providers/registry.py` — `get_llm(definition)` is the LLM entry point; Phase 3 calls this inside `reason_node` to get the `BaseChatModel`
- `eeagentforge/eeagentforge/config/models.py` — `AgentDefinition` with `tools: list[str]`, `max_steps: int`, `system_prompt: str`; all three are directly consumed by Phase 3 runtime
- `eeagentforge/tests/providers/conftest.py` — `patch.object(ProviderClass, '_generate')` mock pattern; Phase 3 tests extend this pattern for LangGraph node testing

### Established Patterns
- Pydantic v2 `BaseModel` with `ConfigDict(extra='forbid')` — use for `StepLog` if it becomes a Pydantic model rather than a dataclass
- `yaml.safe_load()` always — unchanged
- Mock/stub approach in CI: no real API calls, no API keys needed — continue this pattern for Phase 3 tests
- `pytest-asyncio` already in `pyproject.toml` with `asyncio_mode = "auto"` — async tests work out of the box

### Integration Points
- Phase 3 `runtime/` module is consumed by Phase 5 (Agent Factory wraps it)
- Phase 3 `ToolRegistry` is consumed by Phase 5 (factory binds tools to agents at startup)
- Phase 3 `arun()` return signature `(str, list[StepLog])` is consumed by Phase 6 (FastAPI wraps it in SSE stream)
- LangGraph **not yet installed** — Phase 3 must add `langgraph>=1.1.4` and `langgraph-checkpoint-sqlite>=2.0.11` to `pyproject.toml`

</code_context>

<specifics>
## Specific Ideas

- The blocker noted in STATE.md must be resolved before writing any LangGraph code: "Confirm current LangGraph `ainvoke`/`astream`/`astream_events` async API shapes and `recursion_limit` default in current release" — researcher should verify this against current LangGraph 1.x docs before planning.
- `AgentState` must be hard-capped at 12 fields (from PITFALLS.md note in STATE.md decisions).
- The `echo` built-in tool doubles as a smoke test: if the tool call path works with `echo`, the ReAct loop is wired correctly — no network dependencies needed for CI.

</specifics>

<deferred>
## Deferred Ideas

- Streaming token-by-token output during `arun()` (generator / async iterator) — Phase 6 introduces this when SSE is needed; Phase 3 returns after full completion
- Google (Gemini) provider wiring into runtime — Phase 7
- Ollama provider wiring into runtime — Phase 7
- Human-in-the-loop `interrupt` support — not in v1 scope
- `run()` sync wrapper — not provided; callers use `asyncio.run()` if needed

</deferred>

---

*Phase: 03-core-agent-runtime*
*Context gathered: 2026-04-01*
