# Project Research Summary

**Project:** eeAgentForge
**Domain:** YAML-config-driven multi-LLM agent factory framework (developer tooling)
**Researched:** 2026-03-31
**Confidence:** MEDIUM-HIGH

## Executive Summary

eeAgentForge occupies a specific, uncontested niche in the agent framework landscape: YAML-first agent specialization with per-agent LLM selection, per-agent memory strategy, and a developer management UI — none of the major frameworks (LangChain, CrewAI, AutoGen, AgentGPT) occupy this exact position. The recommended approach is to build on LangGraph for the agent execution loop, LiteLLM + LangChain BaseChatModel for LLM provider abstraction, mem0 for persistent memory, and FastAPI for the HTTP layer. The stack is production-grade and actively maintained; the risks are in integration complexity, not technology selection.

The correct build order is strictly dependency-driven: YAML config schema and AgentDefinition first (everything else consumes it), LLM provider abstraction second (testable in isolation), core LangGraph ReAct loop third, mem0 memory integration fourth, Agent Factory fifth, FastAPI API sixth, and Web UI last. Skipping or parallelizing steps that have hard dependencies is the primary source of rework in agent framework projects. The factory abstraction must not be designed before two concrete agents exist — premature factory design is the most common architectural mistake in this domain.

The top risks are: (1) LLM provider-specific message formats leaking into core graph logic (hard to fix after the graph is built), (2) mem0 memory context overwhelming the model's context window as history grows (invisible during early testing), and (3) the LangGraph AgentState growing into an untestable god object. All three are Phase 1 design decisions — they cannot be retrofitted cheaply. The mitigation is to treat the abstraction boundary test ("swap provider by changing one YAML key") as a Phase 1 acceptance criterion.

---

## Key Findings

### Recommended Stack

Python 3.11+ is required (asyncio.TaskGroup, best Pydantic v2 performance). The core runtime is `langgraph>=0.2` + `litellm>=1.40` wrapped via `langchain-community.ChatLiteLLM` to produce a `BaseChatModel`-compatible interface that works with LangGraph's `llm.bind_tools()` uniformly across all providers. `mem0ai>=0.1` handles memory with pluggable backends; Qdrant in-memory for v1 dev, swappable to Qdrant cloud or pgvector for production. FastAPI + uvicorn serves the API; Vite + React + shadcn/ui as static files from FastAPI (no separate frontend server) for the management UI.

**Core technologies:**
- `langgraph>=0.2`: StateGraph ReAct loop, built-in checkpointing, streaming — do not reinvent this
- `litellm>=1.40` via `ChatLiteLLM`: Normalizes tool-call format across Claude/OpenAI/Gemini/Ollama — single `model=` string switches provider
- `mem0ai>=0.1`: Auto-extract/vectorize/recall; pluggable backends; per-user and per-agent scoping
- `pydantic v2 (>=2.6)`: YAML schema validation + `AgentDefinition` data contract — the shared type between all components
- `fastapi>=0.111` + `uvicorn>=0.29`: Async-native API, background tasks for async memory storage
- `qdrant-client>=1.9` + `sentence-transformers>=3.0`: Local vector store + embeddings, no external API key for v1 dev

**What NOT to use:** Full `langchain` package (too heavy), `crewai` or `autogen` (impose conflicting agent loops), `redis` (overkill for v1), `chromadb` (heavier than Qdrant in-memory).

### Expected Features

See `.planning/research/FEATURES.md` for the full feature heat map with complexity ratings.

**Must have (table stakes) — v1:**
- ReAct agent loop — baseline; LangGraph already provides this
- Tool/function calling with allowlists per agent — core use case
- LLM provider abstraction — non-negotiable project constraint
- YAML-first agent specialization — the product identity
- System prompt / persona injection — agent identity
- Conversation history (LangGraph checkpointer) — minimum viable memory
- FastAPI HTTP API + streaming responses — makes the framework usable
- Basic structured logging per turn — first debugging question is "what is my agent doing?"
- Management Web UI — proves the factory concept visually

**Should have (differentiators) — v1/v2:**
- Per-agent LLM selection (different model per agent from YAML)
- Configurable memory strategy per agent (conversation / episodic / none)
- Tool registry with central definitions, per-agent allowlists
- Persona injection template (name, domain, memory context, tool list)
- Schema validation with clear error messages on config load
- Agent hot-reload from updated YAML

**Defer to v2+:**
- Multi-agent handoff / routing (requires factory to be stable first)
- Agent dry-run / introspection mode
- Webhook/event-driven triggers
- Multi-tenant auth
- Agent template marketplace
- Voice/multimodal input

### Architecture Approach

The system is a 9-component layered pipeline: Config Layer → LLM Provider Abstraction → Agent Factory → Agent Runtime (LangGraph) → mem0 Memory Manager + Tool Executor (parallel) → Session Manager → FastAPI API → Web UI. Each layer has a strict boundary: it receives a typed input and produces a typed output. The critical invariant is that provider-specific SDKs are only imported inside the `providers/` module — the LangGraph graph nodes receive a `BaseChatModel` instance and never know which provider they are calling. YAML is read-only config; runtime state lives in LangGraph's MemorySaver checkpointer (keyed by thread_id); memories live in mem0's vector store.

**Major components:**
1. **Config Layer** (`config/`) — YAML → `AgentDefinition` Pydantic object; pure data transformation, no instantiation
2. **Agent Factory** (`factory/`) — `AgentDefinition` → wired `AgentInstance`; thin orchestrator calling LLMResolver, ToolRegistry, MemoryResolver
3. **Agent Runtime** (`runtime/`) — LangGraph StateGraph with nodes: `inject_memory → reason → should_continue → act → (loop) → END`
4. **Memory Manager** (`memory/`) — mem0 wrapper; `add()` runs async as FastAPI BackgroundTask after response
5. **LLM Provider Abstraction** (`providers/`) — `LLMResolver` maps YAML `provider` string → `BaseChatModel` subclass; only location where provider SDKs are imported
6. **Tool Executor** (`tools/`) — provider-neutral `BaseTool` definitions with per-provider format conversion in adapters
7. **Session Manager** (`registry/`) — maps external `session_id` → LangGraph `thread_id`; manages session lifecycle
8. **FastAPI API Layer** (`api/`) — REST endpoints for agents, sessions, configs; calls `AgentService` service layer (never imports LangGraph directly)
9. **Web UI** (`ui/`) — pure presentation; React + Vite + shadcn/ui served as FastAPI static files

### Critical Pitfalls

See `.planning/research/PITFALLS.md` for full detail on all 13 pitfalls with detection signs.

1. **Provider abstraction leaks into graph nodes** — Treat "swap provider by changing one YAML key" as a Phase 1 acceptance criterion. Any `if provider == "anthropic"` inside graph nodes is a blocker. Use `BaseChatModel` as the boundary; never import provider SDKs outside `providers/`.

2. **mem0 context window explosion** — Implement `MemoryBudget` (hard token cap, default 500 tokens / 5 results) before the first agent runs. Use `tiktoken` for counting. Log a warning at 70% of model context window. Retrofit is painful; design before Phase 4.

3. **AgentState god object** — Hard-cap `AgentState` at 8-12 fields at design time. Use nested TypedDicts for scoped concerns (e.g., `MemoryState`). Require justification for each new field addition. Fix in Phase 1 graph design — retrofitting touches every node.

4. **Infinite agent loops** — Add `step_count: int` and `max_steps: int` to `AgentState`. Make `max_steps` a required YAML field with no default. The `should_continue` edge must check step budget, not just tool calls. Design the exit conditions in Phase 1.

5. **YAML config schema complexity explosion** — Enforce a "20-line minimum agent" budget at schema design time. Separate required fields (5-8 core) from optional overrides. Establish sane defaults for all optional fields. Schema complexity compounds — each new field makes the next easier to add.

6. **Premature factory abstraction** — Build two concrete agents (research agent + customer service agent) before extracting the factory. The factory API is derived from observed variation, not hypothetical variation. Do not design `AgentFactory` in Phase 1.

---

## Implications for Roadmap

### Phase 1: Config Foundation + Core Infrastructure
**Rationale:** `AgentDefinition` is the shared data contract consumed by every downstream component. Getting the schema right — with the 20-line minimal agent budget — prevents cascading refactors. LangGraph `MemorySaver`, async infrastructure, and `step_count` exit conditions must also be established here; retrofitting any of these is disproportionately expensive.
**Delivers:** `AgentDefinition` Pydantic model, YAML loader + validator, `AgentState` TypedDict (max 12 fields), `MemorySaver` wired at graph creation, `schema_version` field, conversation history management strategy
**Addresses:** YAML config schema (table stakes), conversation history, structured validation with clear errors
**Avoids:** God object state (Pitfall 3), YAML schema explosion (Pitfall 5), checkpointing retrofit cost (Pitfall 11), missing schema versioning (Pitfall 12)
**Research flag:** Standard patterns (Pydantic v2, LangGraph MemorySaver) — skip deep research, verify API signatures only

### Phase 2: LLM Provider Abstraction + First Agent
**Rationale:** Provider abstraction is testable in isolation before the full graph exists. Building the first two concrete agents (no factory yet) validates the abstraction boundary and surfaces real variation. The "swap provider by one YAML key" acceptance test must pass before Phase 3.
**Delivers:** `BaseLLMProvider` interface, Claude + OpenAI providers, `LLMResolver`, provider compatibility test in CI, two concrete hardcoded agents (research + customer service) running end-to-end
**Addresses:** LLM provider abstraction (table stakes), per-agent LLM selection (differentiator), tool/function calling
**Avoids:** Provider leakage into graph nodes (Pitfall 1), tool definition coupling to provider format (Pitfall 8), async/sync inconsistency (Pitfall 9)
**Research flag:** Verify current `langchain-anthropic`, `langchain-google-genai`, `langchain-community` ChatOllama package names and versions before implementation

### Phase 3: Core Agent Runtime (ReAct Loop + Tools)
**Rationale:** With config schema and LLM abstraction proven, the LangGraph StateGraph can be built against concrete types. Tool registry with allowlists and the ReAct loop are the heart of the system. Step budget termination conditions are built here, not added later.
**Delivers:** `AgentGraph` StateGraph (reason → act → loop), `ToolBase` + `ToolRegistry` with per-agent allowlists, `step_count` / `max_steps` enforcement, 2-3 builtin tools (web search, calculator, file reader), full end-to-end test with hardcoded agent
**Addresses:** ReAct loop (table stakes), tool calling + allowlists (differentiator), persona injection
**Avoids:** Infinite loop (Pitfall 4), tool definition coupling (Pitfall 8)
**Research flag:** Standard LangGraph StateGraph patterns — verify current `astream`/`ainvoke` async API before implementation

### Phase 4: Memory Integration (mem0)
**Rationale:** mem0 is the highest-complexity integration. Isolating it after the core loop is stable makes debugging tractable. `MemoryBudget` token limiting and memory scope strategy (per_agent / per_user / per_session) must be designed before first deployment.
**Delivers:** `MemoryManager` wrapping mem0, `inject_memory` + `store_memory` graph nodes, `MemoryBudget` with token counting, memory strategy YAML config (conversation / episodic / none), async memory storage via FastAPI BackgroundTasks, memory scoping with `user_id` + `agent_id`
**Addresses:** Memory persistence (table stakes), configurable memory strategy per agent (differentiator)
**Avoids:** Context window explosion (Pitfall 2), memory scope conflation (Pitfall 7)
**Research flag:** NEEDS deep research — verify current mem0 `search()`/`add()` API, `user_id`/`agent_id` parameter names, default `limit`, and whether built-in token budget management exists in current version

### Phase 5: Agent Factory + Session Manager
**Rationale:** Factory can only be extracted after two concrete agents (Phase 2) have revealed what actually varies. Factory API is thin orchestration of Phases 1-4 components. Session Manager bridges external session_id to LangGraph thread_id.
**Delivers:** `AgentFactory.build()` (thin orchestrator), `AgentRegistry`, `SessionManager`, `AgentService` service layer (FastAPI decoupling), factory test: YAML → working agent end-to-end
**Addresses:** Agent factory pattern (differentiator), schema validation with fast-fail errors
**Avoids:** Monolithic factory (ARCHITECTURE anti-pattern 2), premature factory abstraction (Pitfall 6), FastAPI coupling to LangGraph internals (Pitfall 13)
**Research flag:** Standard factory + session management patterns — skip deep research

### Phase 6: FastAPI API + Streaming
**Rationale:** All underlying components must be stable before the API surface is locked. Streaming (SSE) requires both FastAPI and LangGraph streaming to work together; defer until the synchronous path is proven.
**Delivers:** REST API (`/agents`, `/sessions`, `/sessions/{id}/chat`, `/configs`), Server-Sent Events for streaming, hot-reload YAML endpoint, API integration tests
**Addresses:** Streaming responses (table stakes), conversation history export, hot-reload (differentiator)
**Avoids:** FastAPI coupling to LangGraph internals via `AgentService` layer (Pitfall 13)
**Research flag:** FastAPI SSE patterns are stable — verify current LangGraph `astream_events` API for streaming integration

### Phase 7: Additional Providers + Gemini/Ollama + Web UI
**Rationale:** Breadth (additional providers, Web UI) extends without blocking depth. UI requires a complete, stable API. Gemini and Ollama providers add provider flexibility without touching core graph logic.
**Delivers:** `GeminiProvider`, `OllamaProvider`, additional builtin tools, React + Vite management UI (agent list, chat interface, config editor, session log), served as FastAPI static files
**Addresses:** Management Web UI (differentiator), Gemini/Ollama support, agent dry-run/introspection
**Avoids:** Provider leakage (providers only in `providers/` module)
**Research flag:** Standard React + shadcn/ui patterns — skip deep research; verify current shadcn/ui component availability

### Phase Ordering Rationale

- Config Layer is Phase 1 because `AgentDefinition` is the shared type consumed by all 8 other components — changing it causes cascading refactors
- LLM abstraction is Phase 2 because it is testable in isolation and the acceptance test (provider swap via YAML) gates all subsequent phases
- Factory is Phase 5, not Phase 1, because factory API must be derived from observed variation in concrete agents — designing it first is the most common architectural mistake in this domain
- mem0 is isolated in Phase 4 because it is the highest integration complexity; layer it on a proven loop, not a hypothetical one
- Web UI is last because it is pure presentation with no business logic and requires a complete, stable API

### Research Flags

**Needs deeper research during planning:**
- **Phase 4 (mem0):** Current `search()`/`add()` API, default `limit`, `user_id`/`agent_id` scoping params, and built-in token budget support — training data may be stale; verify against current mem0 docs before writing any memory code
- **Phase 3 (LangGraph async):** Confirm current `ainvoke`/`astream`/`astream_events` API shapes and whether recursion_limit default is still 25 in current LangGraph release

**Standard patterns (skip research-phase):**
- **Phase 1:** Pydantic v2 YAML validation — well-documented, stable
- **Phase 5:** Factory + session management — established software design patterns
- **Phase 7:** React + shadcn/ui — well-documented, active community
- **Phase 6:** FastAPI SSE — stable API, extensive documentation

---

## Confidence Assessment

| Area | Confidence | Notes |
|------|------------|-------|
| Stack | HIGH | Stable ecosystem; LiteLLM + LangGraph + FastAPI versions cross-referenced; no network verification but training data is recent for these packages |
| Features | MEDIUM | Framework feature comparison based on training knowledge through early 2026; competitive positioning is accurate but competitors may have shipped new features |
| Architecture | MEDIUM-HIGH | Core LangGraph StateGraph + FastAPI patterns are HIGH confidence; mem0 integration specifics are MEDIUM (API may have changed) |
| Pitfalls | HIGH | Most pitfalls are domain-independent design patterns (god object, abstraction leakage, YAGNI); LangGraph-specific pitfalls are well-documented in community |

**Overall confidence:** MEDIUM-HIGH

### Gaps to Address

- **mem0 current API** (verify before Phase 4): `Memory.from_config()` signature, `search()` default `limit`, `user_id`/`agent_id` parameter names, built-in token budget support — consult current mem0ai docs
- **LangGraph async streaming** (verify before Phase 6): Current `astream_events` API shape and recursion_limit default — consult current LangGraph docs
- **LangChain provider packages** (verify before Phase 2): Confirm `langchain-anthropic`, `langchain-google-genai`, `langchain-community` current versions and ChatOllama class location
- **mem0 extraction LLM cost** (operational decision before Phase 4): mem0 requires a separate LLM for memory extraction; confirm cheapest viable option (gpt-4o-mini vs local Ollama) for v1 dev

---

## Sources

### Primary (HIGH confidence — stable, well-documented)
- LangGraph documentation — StateGraph, conditional edges, MemorySaver checkpointing, recursion_limit
- LangChain `BaseChatModel` / `BaseTool` abstraction — provider adapter patterns
- FastAPI documentation — background tasks, SSE streaming, static files
- Pydantic v2 documentation — schema validation, TypedDict
- ReAct paper (Yao et al., 2022) — foundational agent loop pattern

### Secondary (MEDIUM confidence — training knowledge, verify current API)
- mem0ai documentation — `Memory.from_config()`, search/add API, user_id/agent_id scoping
- LiteLLM documentation — `ChatLiteLLM` LangChain wrapper, provider normalization
- Framework comparisons: LangChain, CrewAI, AutoGen, AgentGPT, Semantic Kernel, Haystack, Pydantic AI

### Tertiary (LOW confidence — inference, needs validation)
- mem0 default `search()` limit and built-in token budget behavior — validate against current docs before Phase 4
- LangGraph current `astream_events` API shape — validate against current docs before Phase 6

---
*Research completed: 2026-03-31*
*Ready for roadmap: yes*
