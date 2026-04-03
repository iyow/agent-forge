# Domain Pitfalls: eeAgentForge

**Domain:** Configurable multi-LLM agent factory framework (LangGraph + mem0 + YAML config)
**Researched:** 2026-03-31
**Confidence note:** WebSearch and external fetch tools were unavailable during this session. All findings are drawn from training knowledge of LangGraph, mem0, LLM framework design patterns, and factory/plugin architecture principles. Confidence levels reflect knowledge currency and specificity, not source type.

---

## Critical Pitfalls

Mistakes that cause rewrites or project abandonment.

---

### Pitfall 1: LLM Provider Abstraction That Leaks

**What goes wrong:** The "provider abstraction layer" starts clean but LLM-specific concepts bleed upward into core agent logic. The most common leak sites are: (a) tool calling format differences — Anthropic uses `tool_use` message type, OpenAI uses `tool_calls` in the assistant message, Ollama varies by model; (b) system prompt placement rules — Gemini treats system prompt differently from the others; (c) streaming event shape — each provider emits different event types during streaming; (d) context window limits being hardcoded for one provider.

**Why it happens:** Developers prototype with one provider (usually Claude or OpenAI), wire things together, then try to "just swap the client." But by then the agent loop has assumptions about message format baked in. The LangGraph graph nodes often contain conditional logic like `if "tool_calls" in message` that is provider-specific.

**Consequences:** Every new provider requires touching core agent logic, not just the adapter. Config-driven provider switching breaks silently — the agent runs but tool calls fail or are silently dropped. The "same config, different model" promise of the framework is broken.

**Prevention:**
- Define a canonical internal message format at the abstraction boundary. Convert TO this format on ingress (from LLM response), convert FROM it on egress (to LLM request). The LangGraph graph nodes should never see raw provider messages.
- Use LangChain's `BaseChatModel` interface or write an equivalent `AgentLLM` protocol that normalizes: `invoke()`, `stream()`, `bind_tools()`. Do not call provider SDKs directly from graph nodes.
- In YAML config, test provider switch as a Phase 1 acceptance criterion — if you can't swap providers by changing one config key, the abstraction has already leaked.
- Write a provider compatibility test that runs the same tool-calling scenario across all configured providers as part of CI.

**Detection (warning signs):**
- Any `if provider == "anthropic"` or `if model.startswith("gpt")` logic inside graph nodes or agent loop code
- Tool call parsing code that is not inside the provider adapter
- A test for tool calling that only runs against one provider

**Phase to address:** Core framework phase (Phase 1). Once the agent loop is built with leaking assumptions, fixing it requires rewriting the graph topology.

---

### Pitfall 2: mem0 Memory Context Window Explosion

**What goes wrong:** mem0 retrieves memories as a list of text strings and the naive implementation concatenates all of them into the system prompt unconditionally. As the agent's history grows, the retrieved memories grow, and at some point the full system prompt exceeds the model's context window. This can happen silently — the LLM truncates context rather than raising an error, leading to the agent "forgetting" its system instructions or earlier memories in unpredictable ways.

**Why it happens:** mem0's `search()` returns the top-k relevant memories, but developers often set k too high (default is frequently 10-20), don't account for token count, and don't implement a budget for how much context memory is allowed to consume. The problem is invisible during early testing when memory is sparse.

**Consequences:** Agent behavior degrades as memory fills. The system prompt can be silently truncated on some providers. Different providers handle truncation differently — some error, some silently drop. The bug is hard to reproduce because it requires a mature memory store.

**Prevention:**
- Implement a `MemoryBudget` abstraction at injection time: set a hard token limit for memory context (e.g., 1500 tokens max regardless of retrieval count). Truncate or summarize if over budget.
- In YAML config, expose `memory.max_tokens` and `memory.max_results` as separate configurable parameters. Default to conservative values (500 tokens, 5 results).
- Use `tiktoken` or provider-specific token counting before injecting memory into prompts.
- Track total prompt token count as a metric. Alert (log warning) when approaching 70% of model context window.
- Implement memory compression: when the stored memory count exceeds a threshold, run a summarization pass to merge related memories.

**Detection (warning signs):**
- No token counting anywhere in the memory injection pipeline
- `memory.search(query, limit=20)` with results directly concatenated into prompt
- Tests only run with empty or near-empty memory stores
- No `memory.max_tokens` field in YAML schema

**Phase to address:** Memory architecture phase. Must be designed before first agent is deployed — retrofitting token budgets is painful.

---

### Pitfall 3: LangGraph State Schema Grows Into a God Object

**What goes wrong:** The `AgentState` TypedDict starts with 5 fields and grows to 40+. Every feature adds a field: `current_tool`, `tool_retry_count`, `memory_retrieval_result`, `ui_streaming_buffer`, `last_error_message`, `provider_metadata`, `conversation_id`, `user_preferences`, and so on. The graph nodes all read/write this single blob. Testing any individual node requires constructing a massive fake state object. Conditional edges become impossible to reason about.

**Why it happens:** LangGraph's `StateGraph` makes it trivially easy to add fields. There's no enforced scoping — any node can read any field. The "shared state" model is convenient early and catastrophic later.

**Consequences:** Graph nodes become implicitly coupled through shared state. A change to one node's state fields breaks another node that reads the same field. The graph becomes untestable in isolation. New graph features require understanding the entire state object.

**Prevention:**
- Keep `AgentState` lean: only fields that multiple nodes need to hand off. Target 8-12 fields maximum at design time.
- Use nested TypedDicts for scoped concerns: `class MemoryState(TypedDict)` embedded in `AgentState` rather than flat fields.
- Never put "working variables" for a single node into the global state. If a node needs scratch space, compute it locally and only write the result to state.
- Establish a state review as a design gate: before adding any field to `AgentState`, require a justification for why it must be shared across nodes.
- Design state fields for message passing (what goes in, what comes out), not for node-internal bookkeeping.

**Detection (warning signs):**
- `AgentState` has more than 15 fields
- Fields named `*_temp`, `*_buffer`, `*_working`, `*_intermediate`
- A node that reads more than 5 state fields to compute its output
- Test setup for a single node requires constructing 10+ state fields with placeholder values

**Phase to address:** Phase 1 graph design. Retrofitting is expensive — requires touching every node.

---

### Pitfall 4: Infinite Agent Loops Without Deterministic Exit Conditions

**What goes wrong:** The agent loop has no reliable termination condition. The LLM decides when it's "done" by choosing not to call a tool, but this is non-deterministic. Under edge cases (ambiguous user input, tool errors, unusual LLM responses), the agent cycles indefinitely: calls a tool, gets a result, decides to call another tool, gets another result, and never concludes. In LangGraph, this means the graph runs until the recursion limit (default 25 iterations) and raises a `GraphRecursionError`.

**Why it happens:** Developers rely solely on `should_continue` conditional edge logic that checks `if last_message.tool_calls`, which is the canonical LangGraph pattern. But when tools return errors, the LLM may keep retrying. When the task is genuinely ambiguous, the LLM may keep gathering information. The `recursion_limit` is treated as a safety net rather than a design constraint.

**Consequences:** Long-running and expensive API calls. `GraphRecursionError` surfaces to the user as an unhandled error. Silent infinite retry on tool failures burns token budget. The agent looks "frozen" from the UI perspective.

**Prevention:**
- Add explicit iteration counting to `AgentState`: `step_count: int` and `max_steps: int` (configurable via YAML). The conditional edge checks both the LLM's intent AND the step budget.
- Implement tool-level retry limits: each tool call tracks its own retry count (stored in state or tool invocation metadata). After N retries of the same tool with the same arguments, force a "tool_failed" path.
- Make `max_steps` a required YAML field with no default, forcing the developer to make an explicit choice per agent type.
- The `FINISH` state should be reachable via multiple paths: LLM decides done, step budget exceeded, and error threshold exceeded.
- Log every step with its iteration number. Graph traces should show step counts clearly.

**Detection (warning signs):**
- `max_steps` / `recursion_limit` not present in YAML schema
- No step counter in `AgentState`
- `should_continue` logic only checks `tool_calls` without any iteration gate
- Tests don't include a scenario where the LLM gets stuck in a retry loop

**Phase to address:** Phase 1 agent loop design. The exit condition architecture must be established in the initial graph topology.

---

### Pitfall 5: The YAML Config Schema Becomes Its Own Framework

**What goes wrong:** The YAML config system grows to support every possible configuration permutation. It starts with `model`, `system_prompt`, `tools`, `memory` and grows to nested sub-schemas for tool authentication, memory retrieval strategies, conditional behavior based on user role, per-tool retry policies, custom prompts for each tool's error handling, and so on. The schema itself requires documentation, validation, and versioning. Developers writing agent configs need to understand 50+ YAML keys.

**Why it happens:** Every real agent use case surfaces a new requirement ("what if I want this tool to use a different LLM?", "what if I want memory to be disabled for certain conversation types?"). These requirements are legitimate but the solution — adding more YAML fields — compounds the complexity. The config schema is never designed with a complexity budget.

**Consequences:** New agent creation requires reading extensive documentation. Config validation errors are cryptic. Schema versioning becomes necessary, adding migration overhead. The config file for a "simple" agent is 200 lines. The framework's core value ("one config file, one agent") is lost.

**Prevention:**
- Establish a YAML complexity budget at schema design time: the minimal viable agent config should be under 20 lines. Every addition to the schema must justify pushing above that budget.
- Separate required fields (the 5-8 fields that define every agent) from optional override fields. The schema should have a clear "core" section and an "advanced" section.
- Prefer convention over configuration: establish sane defaults for every optional field. An agent config without a `memory` section should mean "use the default memory strategy," not "error."
- Implement schema validation with Pydantic models (not raw YAML parsing). The Pydantic models serve as the canonical documentation of the schema.
- Resist adding per-tool configuration to the agent-level YAML. Tool config belongs in tool definitions, not agent definitions.
- Design YAML schema for the 80% case first. The 20% edge cases can be handled by extending through code, not by adding YAML fields.

**Detection (warning signs):**
- A new developer cannot write a minimal working agent config from memory after reading it once
- The schema validator is a hand-written recursive parser rather than Pydantic
- Agent YAML files in examples are over 50 lines
- Different agents reuse the same YAML blocks (copy-paste of nested config), indicating a missing inheritance or defaults mechanism

**Phase to address:** Phase 1 config system design. Schema complexity compounds — each new field makes the next one easier to add.

---

### Pitfall 6: Factory Pattern Applied Before Variability Is Understood

**What goes wrong:** The "agent factory" abstraction is designed before there are multiple real agents to derive from it. The developer creates `AgentFactory.create(config)` that handles every possible agent type through if/else branching or plugin registries, but the abstraction is based on hypothetical variation rather than observed variation. The factory handles cases that never occur. When a real new agent type arrives, it doesn't fit the factory's assumptions and requires either hacking the factory or bypassing it.

**Why it happens:** The name "factory" implies generality and the developer designs for maximal generality upfront. It feels like the right architecture. The problem is that good abstractions are extracted from concrete cases, not designed ahead of them.

**Consequences:** The factory is complex but not actually flexible for the real cases. New agent types require understanding and modifying the factory, not just writing a config. The factory becomes a bottleneck rather than an accelerator.

**Prevention:**
- Build the first two concrete agents (e.g., research agent and customer service agent) without any factory abstraction. Only extract the factory after you have seen what the two implementations share.
- The factory's job is to instantiate a configured agent, not to contain agent behavior. If the factory contains if/else logic for agent type, that is a smell — agent type behavior belongs in the agent config or in composable components.
- Design for 3 agents minimum before committing the factory API. The API should be driven by: what do all agents need at creation time? What varies?
- The factory pattern is appropriate for: shared initialization (LLM client setup, memory client setup, tool registry loading). It is inappropriate for: encoding agent-type-specific behavior, handling validation for each agent type.

**Detection (warning signs):**
- `AgentFactory` has more than 100 lines before the first full agent is built
- Factory code contains `if agent_type == "research"` or similar type-checking
- Factory is designed before two concrete agents exist
- Writing a new agent type requires modifying `AgentFactory`

**Phase to address:** Phase 2 (after first agent is proven). Do not design the factory in Phase 1.

---

## Moderate Pitfalls

---

### Pitfall 7: Memory Scope Conflation (Per-User vs Per-Agent vs Global)

**What goes wrong:** mem0 is initialized without a clear `user_id` and `agent_id` scoping strategy. All agents share the same memory store, or memories from one user's session bleed into another user's context. In a single-user v1 system this is invisible, but the architecture decision locks in when the framework grows.

**Prevention:**
- In YAML config, require explicit `memory.scope` field: `per_agent`, `per_user`, `shared`, or `per_session`. Default to `per_agent`.
- Use mem0's `user_id` and `agent_id` parameters consistently from day one. Never call `memory.add()` or `memory.search()` without both parameters.
- Design the memory scoping strategy before writing any agent code. Document the scoping rules in the YAML schema.

**Phase to address:** Memory architecture phase (before first agent).

---

### Pitfall 8: Tool Definition Tightly Coupled to LLM Format

**What goes wrong:** Tools are defined as OpenAI function-calling JSON schemas and passed directly to the LLM. When switching providers, the tool definition format must change (Anthropic tools use `input_schema`, OpenAI uses `parameters`, Gemini uses `function_declarations`). The tool definition becomes part of the provider leakage problem.

**Prevention:**
- Define tools in a provider-neutral format (e.g., a Python dataclass or Pydantic model). The provider adapter is responsible for converting to the LLM's expected format.
- Use LangChain's `@tool` decorator or `BaseTool` as the canonical tool definition — it handles format conversion per provider.
- Test tool invocation across all configured providers as part of CI.

**Phase to address:** Phase 1 (concurrent with provider abstraction).

---

### Pitfall 9: Async/Sync Inconsistency in Agent Loop

**What goes wrong:** Some tool implementations are synchronous (file I/O, CPU-bound), some are async (HTTP requests, database calls). LangGraph's `async` graph execution mode requires all nodes to be async. Mixing sync and async causes: blocking the event loop during sync tool calls, subtle bugs where async context is lost, and performance bottlenecks.

**Prevention:**
- Mandate that all tool implementations are async (`async def`). Wrap sync tools with `asyncio.to_thread()` in the tool adapter.
- Run the LangGraph graph in async mode from the start (`astream`, `ainvoke`). Do not use synchronous `invoke` and then migrate.
- FastAPI is already async — align the entire stack (LangGraph async, tools async, FastAPI async) from Phase 1.

**Phase to address:** Phase 1.

---

### Pitfall 10: Missing Conversation History Management Strategy

**What goes wrong:** The agent accumulates full conversation history in `AgentState.messages` indefinitely. Long conversations exceed context window limits. The typical fix (truncating to last N messages) loses critical early context. There is no strategy for summarizing or compressing conversation history.

**Prevention:**
- Implement a `ConversationManager` that applies a configurable strategy: `keep_last_n`, `summarize_on_overflow`, or `sliding_window`. Make the strategy a YAML config option.
- Set a conservative default (e.g., keep last 20 messages) and log a warning when the threshold is reached.
- Distinguish between conversation history (what was said) and memory (what should be remembered long-term). mem0 handles the latter; the former needs its own management.

**Phase to address:** Phase 1 (part of state schema design).

---

## Minor Pitfalls

---

### Pitfall 11: LangGraph Checkpointing Not Designed Early Enough

**What goes wrong:** LangGraph's built-in checkpointing (for pause/resume and human-in-the-loop) requires a `MemorySaver` or `SqliteSaver` configured at graph creation time. Adding it after the graph is designed and the FastAPI layer is built requires wiring through thread IDs, changing how graphs are invoked, and updating the API interface. Retrofitting is disproportionately painful.

**Prevention:** Even if pause/resume is not a v1 feature, configure `MemorySaver` as the checkpointer from the start. The overhead is zero in development. Enabling it later is a config change; removing it and re-adding it is a refactor.

**Phase to address:** Phase 1 infrastructure.

---

### Pitfall 12: YAML Schema Version Not Tracked From Day One

**What goes wrong:** The YAML config schema changes between phases without a version field. Existing agent configs break. There is no migration path. Users of the framework have no way to know which schema version their config targets.

**Prevention:** Add `schema_version: "1.0"` as a required top-level field in every agent YAML from the first release. Implement a schema version check on config load. Write a migration script when breaking changes are introduced.

**Phase to address:** Phase 1 config system.

---

### Pitfall 13: FastAPI Endpoint Design Couples to LangGraph Internals

**What goes wrong:** FastAPI endpoints directly import LangGraph graph objects, invoke graphs inline, and return raw graph state dictionaries. When the graph is refactored (state schema changes, node names change), the API layer breaks. The API is tightly coupled to the framework internals.

**Prevention:** Introduce an `AgentService` layer between FastAPI and LangGraph. FastAPI routes call `AgentService.run(agent_id, input)`. `AgentService` owns the graph instantiation and invocation. API response schemas are defined independently of `AgentState`.

**Phase to address:** Phase 2 (when FastAPI is introduced).

---

## Phase-Specific Warnings

| Phase Topic | Likely Pitfall | Mitigation |
|-------------|---------------|------------|
| LLM provider abstraction layer | Provider-specific message format leaking into graph nodes | Define canonical internal message format before any graph nodes are written |
| LangGraph state schema design | God object state grows unbounded | Hard cap at design time: 8-12 fields, justified additions only |
| mem0 memory injection | Context window explosion from uncapped memory retrieval | Implement `MemoryBudget` with token counting before first agent runs |
| YAML config schema | Schema complexity compounds with each new agent type | Fix core schema (20-line minimum agent) before adding second agent |
| Agent factory design | Premature abstraction before variability is observed | Build 2 concrete agents first, extract factory after, not before |
| Tool definition | Tool format tied to one provider's JSON schema | Use LangChain BaseTool or custom neutral format with per-provider adapters |
| Agent loop termination | Infinite loops hitting recursion_limit | Step counter + max_steps in YAML required before first demo |
| Conversation history | Context window overflow from full history accumulation | ConversationManager with configurable strategy before first long-running test |
| Async consistency | Sync tools blocking async event loop | All tools async from Phase 1; no sync/async mixing |
| LangGraph checkpointing | Retrofit cost is high if skipped | Configure MemorySaver at graph creation even if unused in v1 |

---

## Confidence Assessment

| Pitfall Area | Confidence | Notes |
|---|---|---|
| LLM provider abstraction leaking | HIGH | Well-documented across LangChain/LangGraph community. The message format differences between providers are factual and stable. |
| LangGraph state schema (God object) | HIGH | Core StateGraph design constraint documented in LangGraph architecture. Training data includes multiple post-mortems. |
| mem0 context window explosion | MEDIUM | mem0-specific behavior based on documented API behavior and general RAG memory injection patterns. mem0 API may have changed since training cutoff. Verify `search()` defaults and token handling against current docs. |
| Infinite agent loop termination | HIGH | `GraphRecursionError` and the `recursion_limit` default of 25 are well-documented LangGraph behaviors. Step-counter pattern is standard practice. |
| YAML config complexity explosion | HIGH | Common pattern in configuration-driven frameworks (Kubernetes, Ansible, etc.). The specific failure mode is well understood. |
| Factory pattern over-engineering | HIGH | Classic software design anti-pattern (YAGNI / premature abstraction). Domain-independent but especially acute for agent frameworks where variability is poorly understood early. |
| Tool definition coupling | HIGH | Provider tool schema format differences are factual and documented. |
| Async/sync inconsistency | HIGH | Python asyncio + LangGraph async mode behavior is factual. |
| Memory scope conflation | MEDIUM | mem0's scoping parameters (`user_id`, `agent_id`) are documented but defaults and behavior may vary by version. Verify current docs. |
| LangGraph checkpointing | MEDIUM | MemorySaver API is stable but exact retrofitting cost is an estimate based on framework architecture knowledge. |

---

## Gaps to Address

- **mem0 current API**: Token counting behavior, default `limit` for `memory.search()`, and whether mem0 has built-in context budget management in current versions — verify against current docs before Phase 1.
- **LangGraph recursion_limit default**: Verify the current default is still 25 iterations (may have changed in recent LangGraph releases).
- **mem0 scoping parameters**: Verify current `user_id` / `agent_id` parameter names and behavior in the latest mem0 release.
- **LangGraph async graph execution**: Confirm `astream` / `ainvoke` API stability and whether there are new patterns for async tool execution in current LangGraph.
- **YAML schema validation**: Pydantic v2 vs v1 API differences — the project's Python version and Pydantic version selection will affect validation patterns.

---

## Sources

All findings are from training knowledge (knowledge cutoff approximately early 2025). External web search and documentation fetch were unavailable during this research session.

Primary knowledge sources applied:
- LangGraph documentation and architecture concepts (StateGraph, reducers, conditional edges, checkpointing, recursion_limit)
- mem0 documentation and API design (search, add, user_id/agent_id scoping)
- LangChain BaseChatModel / BaseTool abstraction patterns
- General software engineering patterns: factory method, abstraction leakage, YAGNI, God object anti-pattern
- Async Python (asyncio, event loop blocking, `asyncio.to_thread`)
- Configuration-driven framework design (lessons from Kubernetes, Ansible, and similar YAML-heavy systems)

**Verification recommended before Phase 1:** Consult current LangGraph and mem0 documentation for items flagged MEDIUM confidence above.
