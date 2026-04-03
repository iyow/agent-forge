# Phase 4: Memory Integration - Context

**Gathered:** 2026-04-02
**Status:** Ready for planning

<domain>
## Phase Boundary

Layer mem0 persistent memory with token budgeting onto the proven LangGraph runtime from Phase 3.
Agents configured as `persistent` recall relevant facts from prior sessions; agents configured as
`none` receive zero memory context. Two agents running in parallel never share memories.

**In scope:** mem0 integration in `reason_node`, agent_id isolation, token budget via top_k,
session_only semantics clarification, RUNTIME-04 structured output (post-ReAct extraction step).

**Out of scope:** LangGraph checkpointer / session_id management (Phase 5), SSE streaming of
memories (Phase 6), additional LLM providers (Phase 7).

</domain>

<decisions>
## Implementation Decisions

### session_only Strategy (MEMORY-01)
- **D-01:** A "session" equals exactly one `arun()` call. The caller manages conversation history
  by passing the full messages list to each `arun()` call.
- **D-02:** MEMORY-01 (keep full conversation history within a session) is already satisfied by
  Phase 3's existing runtime — no new infrastructure needed.
- **D-03:** `session_only` strategy = no mem0 involvement at all. Only the message list passed
  to `arun()` is used. mem0 is only activated for `persistent` strategy.
- **D-04:** Rationale: Phase 5 (Agent Factory + Session Manager) is explicitly designed to
  introduce session_id and checkpointer. Phase 4 must not do Phase 5's job early.

### mem0 Persistent Memory (MEMORY-02, MEMORY-04)
- **D-05:** Only `persistent` strategy agents call mem0. On each `arun()` turn:
  1. `memory.search(query=user_message, agent_id=definition.agent_id, limit=top_k)` — retrieve
  2. Build memory SystemMessage block and inject before LLM call
  3. After LLM response, `memory.add(messages=turn_messages, agent_id=definition.agent_id)` — store
- **D-06:** Agent memories are scoped by `definition.agent_id` (the YAML `agent_id` field).
  Each agent has its own isolated memory namespace in mem0. Different agents never share memories.

### Token Budget (MEMORY-03)
- **D-07:** Token budget is enforced by `top_k` limit on the mem0 `search()` call. Default: `top_k=5`.
- **D-08:** mem0's search already ranks by relevance — top_k=5 returns the 5 most relevant
  memories. No tiktoken dependency, no character counting. Simple and zero extra deps.
- **D-09:** `top_k` is a module-level constant in the memory module (not YAML-configurable in v1).
  Can be promoted to `AgentDefinition` in a future phase if needed.

### Memory Injection Format (reason_node)
- **D-10:** Retrieved memories are injected as a separate `SystemMessage` immediately after the
  agent's main `system_prompt` SystemMessage.
- **D-11:** Format of the injected SystemMessage:
  ```
  Relevant memories:
  - <memory_text_1>
  - <memory_text_2>
  ...
  ```
- **D-12:** If no memories are retrieved (new agent or no relevant history), the memory
  SystemMessage is omitted entirely — the LLM receives only the original system_prompt.

### none Strategy (MEMORY-05)
- **D-13:** When `memory.strategy == "none"`, `reason_node` skips all mem0 calls entirely.
  No memory SystemMessage is added. The LLM receives only the system_prompt and the message list.
- **D-14:** Implementation: a simple `if strategy == "persistent": ...` guard in `reason_node`.
  `session_only` and `none` both skip mem0 — only `persistent` triggers mem0 search/add.

### RUNTIME-04: Structured Output
- **D-15:** `output_schema` parameter in `arun()` is now fully implemented (not a stub).
- **D-16:** Implementation: ReAct loop runs normally. After `final_answer` is extracted, if
  `output_schema is not None`, call `llm.with_structured_output(output_schema).invoke(...)` with
  the final_answer as input to produce a structured response.
- **D-17:** The structured extraction is a single post-processing LLM call — it does NOT affect
  tool calling, memory injection, or StepLog generation.
- **D-18:** Return type when `output_schema` is set: `(structured_result: Any, logs: list[StepLog])`.
  When `output_schema` is `None` (default), return type is unchanged: `(str, list[StepLog])`.

### Claude's Discretion
- mem0 `Memory()` instantiation pattern (constructor args vs `from_config()`)
- Exact mem0 API call signatures (`user_id` vs `agent_id` param names — researcher must verify)
- How to handle mem0 search failures gracefully (log error, return no memories, continue execution)
- Whether memory module lives in `eeagentforge/memory/` or as a helper in `eeagentforge/runtime/`
- LangGraph checkpointer is NOT added in Phase 4 (that is Phase 5 work)

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Phase Contracts (Inputs to Phase 4)
- `.planning/phases/01-config-foundation/01-CONTEXT.md` — `MemoryConfig` schema (D-08 to D-11):
  `strategy`, `vector_store`, `extraction_model`, `embedder` fields; all locked, no changes in Phase 4
- `.planning/phases/03-core-agent-runtime/03-CONTEXT.md` — `reason_node` design (D-02, D-04):
  memory injection point is inside `reason_node`; `AgentState` field cap at 12
- `eeagentforge/eeagentforge/config/models.py` — `AgentDefinition.memory` (MemoryConfig) and
  `AgentDefinition.agent_id` — agent_id is the isolation key for mem0

### Runtime Source (Integration Points)
- `eeagentforge/eeagentforge/runtime/nodes.py` — `build_nodes()` / `reason_node`: this is where
  memory injection and RUNTIME-04 structured output logic will be added
- `eeagentforge/eeagentforge/runtime/agent.py` — `AgentRuntime.arun()`: `output_schema` param
  is currently stubbed here; Phase 4 wires the post-ReAct extraction call

### Requirements
- `.planning/REQUIREMENTS.md` §MEMORY-01–05 — All 5 memory requirements with acceptance criteria
- `.planning/REQUIREMENTS.md` §RUNTIME-04 — Structured output requirement

### Technology Stack
- `.planning/research/STACK.md` §Memory Layer — `mem0ai ^1.0.9`, `chromadb ^1.5.5`; mem0 1.0.x
  stable API surface (note: pre-Phase 4 blocker in STATE.md: verify `search()`/`add()` API,
  `user_id` vs `agent_id` param names, and built-in token budget behavior before implementation)
- `.planning/research/STACK.md` §What NOT to Use — `ConversationBufferMemory` / `ConversationSummaryMemory`
  are legacy; do NOT use for memory management

### Architecture
- `.planning/research/ARCHITECTURE.md` — Memory layer design; mem0 `Memory.from_config()` pattern;
  `agent_id` as isolation key

### Roadmap
- `.planning/ROADMAP.md` §Phase 4 — 4 success criteria defining "done" for this phase

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `eeagentforge/eeagentforge/runtime/nodes.py` — `build_nodes(llm, tools, definition)` returns
  `(reason_node, tool_node)` closures; memory injection slots directly into `reason_node` before
  the `all_messages` assembly line
- `eeagentforge/eeagentforge/runtime/agent.py` — `AgentRuntime.arun()` has `output_schema=None`
  stub already wired in signature; Phase 4 adds the post-ReAct extraction call
- `eeagentforge/eeagentforge/config/models.py` — `AgentDefinition.memory` (MemoryConfig) with
  `strategy`, `vector_store`, `extraction_model`, `embedder`; `agent_id` field for isolation

### Established Patterns
- Pydantic v2 `BaseModel` with `ConfigDict(extra='forbid')` — continue for any new config models
- Async-first: all LLM calls in Phase 3 are `await llm.ainvoke(...)` — mem0 may be sync; wrap
  with `asyncio.get_event_loop().run_in_executor()` if needed
- Mock/stub approach in CI: no real API calls — mem0 must be mockable in tests (patch `Memory.search`
  and `Memory.add`)
- `get_llm(definition)` factory pattern — similar lazy-import and dependency injection pattern
  should be used for the memory module

### Integration Points
- `reason_node` in `nodes.py`: memory injection happens here, between system_prompt construction
  and `llm_with_tools.ainvoke(all_messages)` call
- `AgentRuntime.arun()` in `agent.py`: RUNTIME-04 post-processing happens here, after
  `_extract_final_answer()` returns, before the function returns its result
- `pyproject.toml`: `mem0ai>=1.0.9` and `chromadb>=1.5.5` must be added to dependencies
- `AgentState` currently has 3 fields — memory does NOT add new AgentState fields (closures only)

</code_context>

<specifics>
## Specific Ideas

- The pre-Phase 4 blocker from STATE.md is critical: researcher must verify mem0 1.0.x API
  (specifically: `search()` signature, `add()` signature, and whether `agent_id` or `user_id`
  is the correct isolation parameter) before writing any implementation code.
- `top_k=5` is a reasonable starting default — enough context without overwhelming the LLM.
- The memory SystemMessage format should feel like background knowledge, not a data dump.
  Example: `"Relevant memories:\n- User prefers concise answers\n- User is building a Python framework"`

</specifics>

<deferred>
## Deferred Ideas

- `top_k` as YAML-configurable field — promote to `AgentDefinition.memory.top_k` in Phase 5+
- LangGraph SQLite checkpointer + session_id for multi-call sessions — Phase 5 responsibility
- Memory management UI (view/delete agent memories) — Phase 7
- `session_only` with within-session mem0 extraction — out of v1 scope entirely
- Async mem0 client — if mem0 1.0.x ships a true async client, migrate in Phase 6+

### Reviewed Todos (not folded)
None reviewed — no matching todos found for Phase 4.

</deferred>

---

*Phase: 04-memory-integration*
*Context gathered: 2026-04-02*
