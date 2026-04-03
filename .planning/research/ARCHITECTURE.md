# Architecture Patterns: eeAgentForge

**Domain:** Universal Agent Factory Framework
**Researched:** 2026-03-31
**Overall confidence:** MEDIUM-HIGH (core patterns verified through training knowledge of LangGraph, mem0, FastAPI; live doc fetch unavailable due to network restrictions — flag for pre-implementation verification)

---

## Recommended Architecture

### System Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                        eeAgentForge System                          │
│                                                                     │
│  ┌───────────────┐    ┌─────────────────┐    ┌───────────────────┐ │
│  │   Web UI      │    │   REST API      │    │  CLI / SDK        │ │
│  │  (React/Vue)  │───▶│   (FastAPI)     │◀───│  (Python)         │ │
│  └───────────────┘    └────────┬────────┘    └───────────────────┘ │
│                                │                                    │
│                    ┌───────────▼────────────┐                      │
│                    │    Agent Registry       │                      │
│                    │  (Session Manager)      │                      │
│                    └───────────┬────────────┘                      │
│                                │                                    │
│              ┌─────────────────▼─────────────────┐                 │
│              │         Agent Factory              │                 │
│              │  ┌─────────────────────────────┐  │                 │
│              │  │   YAML Config Loader        │  │                 │
│              │  │   Config Validator          │  │                 │
│              │  │   AgentDefinition Parser    │  │                 │
│              │  └──────────────┬──────────────┘  │                 │
│              │                 │                  │                 │
│              │  ┌──────────────▼──────────────┐  │                 │
│              │  │   Agent Builder             │  │                 │
│              │  │   LLM Provider Resolver     │  │                 │
│              │  │   Tool Registry Loader      │  │                 │
│              │  │   Memory Config Resolver    │  │                 │
│              │  └──────────────┬──────────────┘  │                 │
│              └─────────────────┼─────────────────┘                 │
│                                │                                    │
│         ┌──────────────────────▼──────────────────────┐            │
│         │              Agent Runtime                   │            │
│         │  ┌───────────────┐  ┌──────────────────────┐│            │
│         │  │  LangGraph    │  │    mem0 Memory       ││            │
│         │  │  StateGraph   │◀─▶│    Manager           ││            │
│         │  │  (ReAct Loop) │  │  (inject / store)    ││            │
│         │  └───────┬───────┘  └──────────────────────┘│            │
│         │          │                                   │            │
│         │  ┌───────▼───────┐  ┌──────────────────────┐│            │
│         │  │  LLM Provider │  │    Tool Executor      ││            │
│         │  │  Abstraction  │  │   (registered tools)  ││            │
│         │  └───────────────┘  └──────────────────────┘│            │
│         └────────────────────────────────────────────┘            │
│                                                                     │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │                   Provider Backends                          │   │
│  │  [Anthropic Claude]  [OpenAI]  [Google Gemini]  [Ollama]   │   │
│  └─────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Component Boundaries

### Component 1: Configuration Layer

**Responsibility:** Parse, validate, and normalize YAML agent definitions into structured `AgentDefinition` objects.

**Files:** `config/loader.py`, `config/validator.py`, `config/models.py`

| Sub-component | Responsibility | Communicates With |
|---------------|---------------|-------------------|
| `YAMLLoader` | Read YAML files, resolve includes/inheritance | File system |
| `ConfigValidator` | Pydantic schema enforcement, required field checks | `YAMLLoader` |
| `AgentDefinition` | Typed dataclass representing a fully-parsed agent spec | `AgentFactory`, tests |

**Communicates with:** Agent Factory (downstream consumer of parsed definitions)

**Does NOT:** Instantiate anything. Pure data transformation.

---

### Component 2: Agent Factory

**Responsibility:** Convert an `AgentDefinition` into a fully wired, runnable `AgentInstance`.

**Files:** `factory/agent_factory.py`, `factory/llm_resolver.py`, `factory/tool_registry.py`, `factory/memory_resolver.py`

| Sub-component | Responsibility | Communicates With |
|---------------|---------------|-------------------|
| `AgentFactory` | Orchestrate build: LLM + tools + memory + graph | Config Layer, Runtime Layer |
| `LLMResolver` | Map provider string → concrete `BaseChatModel` instance | LLM Provider Abstraction |
| `ToolRegistry` | Map tool name strings → callable tool implementations | Tool Executor |
| `MemoryResolver` | Map memory strategy string → mem0 config | mem0 Memory Manager |

**Communicates with:** Config Layer (receives `AgentDefinition`), Runtime Layer (produces `AgentInstance`)

**Does NOT:** Execute agents, handle HTTP, manage sessions.

---

### Component 3: LLM Provider Abstraction Layer

**Responsibility:** Provide a unified interface over Claude, OpenAI, Gemini, and Ollama so the rest of the system never imports a provider-specific SDK directly.

**Files:** `providers/base.py`, `providers/anthropic.py`, `providers/openai.py`, `providers/gemini.py`, `providers/ollama.py`, `providers/registry.py`

| Sub-component | Responsibility | Communicates With |
|---------------|---------------|-------------------|
| `BaseLLMProvider` | Abstract interface: `chat(messages, **kwargs) → str` | Agent Factory, LangGraph nodes |
| `AnthropicProvider` | Wraps `langchain_anthropic.ChatAnthropic` | Anthropic API |
| `OpenAIProvider` | Wraps `langchain_openai.ChatOpenAI` | OpenAI API |
| `GeminiProvider` | Wraps `langchain_google_genai.ChatGoogleGenerativeAI` | Google API |
| `OllamaProvider` | Wraps `langchain_community.ChatOllama` | Local Ollama server |
| `ProviderRegistry` | Map `"claude"/"openai"/"gemini"/"ollama"` → provider class | `LLMResolver` |

**Design choice:** Use `langchain_core.language_models.BaseChatModel` as the unifying interface. All providers already implement this contract. `LLMResolver` instantiates the appropriate subclass based on the `model.provider` field in the YAML config.

**Communicates with:** Agent Factory (receives provider ID), external LLM APIs

**Does NOT:** Know about tools, memory, or sessions.

---

### Component 4: Agent Runtime

**Responsibility:** Execute the ReAct loop using LangGraph `StateGraph`. This is where the agent actually thinks and acts.

**Files:** `runtime/agent_graph.py`, `runtime/state.py`, `runtime/nodes.py`

| Sub-component | Responsibility | Communicates With |
|---------------|---------------|-------------------|
| `AgentState` | Typed `TypedDict` holding messages, memory, metadata | LangGraph internal |
| `AgentGraph` | `StateGraph` definition: reason node → act node → loop | LLM Provider, Tool Executor |
| `reason_node` | Call LLM with current state + injected memories | LLM Provider Abstraction |
| `act_node` | Execute tool calls from LLM response | Tool Executor |
| `should_continue` | Edge condition: tool calls? → act. Final answer? → END | Graph routing |

**LangGraph graph structure:**

```
START → inject_memory → reason → should_continue?
                                     ↓ tool_call
                                    act → reason
                                     ↓ final_answer
                                    END
```

**Communicates with:** LLM Provider (via `reason_node`), Tool Executor (via `act_node`), mem0 Memory Manager (via `inject_memory` node)

---

### Component 5: mem0 Memory Manager

**Responsibility:** Abstract all memory operations — store, retrieve, and inject memories — into the agent loop.

**Files:** `memory/manager.py`, `memory/strategies.py`

| Sub-component | Responsibility | Communicates With |
|---------------|---------------|-------------------|
| `MemoryManager` | Unified interface: `add(text, user_id)`, `search(query, user_id)` | mem0 Python SDK |
| `MemoryInjector` | Format retrieved memories into system prompt context | Agent Runtime |
| `StrategyConfig` | Map strategy names from YAML to mem0 config params | `MemoryResolver` |

**Memory injection flow:**

```
1. User message arrives at agent
2. MemoryManager.search(user_message, user_id=session.user_id)
3. Top-K memories returned as list[str]
4. MemoryInjector formats them as:
   "<memory_context>\n- {memory_1}\n- {memory_2}\n</memory_context>"
5. This string prepended to system prompt for current LLM call
6. After agent response, MemoryManager.add(conversation_turn, user_id) runs async
```

**Communicates with:** mem0 SDK (external), Agent Runtime (`inject_memory` node), Agent Factory (for initialization)

**Does NOT:** Manage session IDs (that's the Session Manager's job), or directly call the LLM.

---

### Component 6: Tool Executor

**Responsibility:** Load, register, and execute tools defined in the YAML config.

**Files:** `tools/registry.py`, `tools/base.py`, `tools/builtin/`, `tools/custom/`

| Sub-component | Responsibility | Communicates With |
|---------------|---------------|-------------------|
| `ToolBase` | Abstract class with `name`, `description`, `run(input)` | LangGraph `act_node` |
| `ToolRegistry` | Map tool name → `ToolBase` instance | Agent Factory, act_node |
| `builtin/` | Bundled tools: web search, calculator, file reader | ToolRegistry |
| `custom/` | User-defined tools loaded from config paths | ToolRegistry |

**Communicates with:** Agent Runtime (called from `act_node`), Agent Factory (registered during build)

---

### Component 7: Agent Registry / Session Manager

**Responsibility:** Track all active agent instances, manage session lifecycle (create, resume, terminate), and provide thread-safe lookup.

**Files:** `registry/session_manager.py`, `registry/agent_registry.py`

| Sub-component | Responsibility | Communicates With |
|---------------|---------------|-------------------|
| `AgentRegistry` | Map agent definition name → `AgentInstance` prototype | Agent Factory |
| `SessionManager` | Map session_id → running agent + conversation history | FastAPI API layer |
| `SessionState` | Dataclass: session_id, agent_name, user_id, created_at, thread_id | SessionManager |

**Session model:** Each user conversation gets a `session_id`. The LangGraph `checkpointer` (using `MemorySaver` for v1 / Postgres for v2) persists conversation threads keyed by `thread_id`. Session Manager maps external `session_id` → LangGraph `thread_id`.

**Communicates with:** FastAPI API layer (receives session requests), Agent Factory (requests agent builds), Agent Runtime (passes `thread_id` for graph invocation)

---

### Component 8: FastAPI API Layer

**Responsibility:** Expose REST endpoints for agent management, session creation, and message routing.

**Files:** `api/main.py`, `api/routers/agents.py`, `api/routers/sessions.py`, `api/routers/configs.py`, `api/schemas.py`

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/agents` | GET | List all registered agent definitions |
| `/agents/{name}` | GET | Get agent definition details |
| `/agents/{name}/reload` | POST | Hot-reload agent from updated YAML |
| `/sessions` | POST | Create new session for an agent |
| `/sessions/{id}/chat` | POST | Send message, receive response |
| `/sessions/{id}/history` | GET | Get conversation history |
| `/sessions/{id}` | DELETE | Terminate session |
| `/configs` | GET/POST | CRUD for YAML configs via API |

**Communicates with:** Session Manager, Agent Registry

**Does NOT:** Implement agent logic, touch LLMs, or manage memory directly.

---

### Component 9: Web UI

**Responsibility:** Visual management interface for creating, configuring, and interacting with agents.

**Files:** `ui/` (separate frontend project, React or lightweight vanilla)

| View | Purpose |
|------|---------|
| Agent List | Browse registered agents, status, last active |
| Agent Detail | View config, edit YAML inline, hot-reload |
| Chat Interface | Converse with a selected agent in a session |
| Session Log | View conversation history and memory extractions |

**Communicates with:** FastAPI API Layer (REST calls only)

**Does NOT:** Have any business logic — pure presentation layer.

---

## Data Flow: Config to Agent Instantiation

```
YAML File
    │
    ▼
YAMLLoader.load("agents/research-agent.yaml")
    │ returns raw dict
    ▼
ConfigValidator.validate(raw_dict)
    │ raises on schema violations
    ▼
AgentDefinition(
  name="research-agent",
  model=ModelConfig(provider="claude", model_id="claude-3-5-sonnet-20241022", temperature=0.3),
  tools=["web_search", "calculator"],
  memory=MemoryConfig(strategy="conversation", top_k=5),
  system_prompt="You are a research specialist...",
  max_iterations=10
)
    │
    ▼
AgentFactory.build(definition: AgentDefinition)
    │
    ├── LLMResolver.resolve(definition.model)
    │       └── returns ChatAnthropic(model="claude-3-5-sonnet...", temperature=0.3)
    │
    ├── ToolRegistry.load(definition.tools)
    │       └── returns [WebSearchTool(), CalculatorTool()]
    │
    ├── MemoryResolver.configure(definition.memory)
    │       └── returns MemoryManager(strategy="conversation", top_k=5)
    │
    └── AgentGraph.build(llm, tools, memory_manager, system_prompt)
            └── returns compiled StateGraph (runnable)
    │
    ▼
AgentInstance(
  name="research-agent",
  graph=<compiled StateGraph>,
  memory_manager=<MemoryManager>,
  definition=<AgentDefinition>
)
    │
    ▼
AgentRegistry.register("research-agent", instance)
    │
    ▼
[ Ready to serve sessions ]
    │
    ▼
SessionManager.create_session(agent_name="research-agent", user_id="user-123")
    │
    ▼
session = Session(id="sess-abc", thread_id="thread-xyz", agent="research-agent")
    │
    ▼
POST /sessions/sess-abc/chat { message: "Find recent papers on LLM memory" }
    │
    ▼
graph.invoke(
  { messages: [...], user_id: "user-123" },
  config={ configurable: { thread_id: "thread-xyz" } }
)
    │
    ├── inject_memory node → MemoryManager.search(query, user_id) → prepend to system
    ├── reason node → LLM call → tool calls or final answer
    ├── act node → ToolExecutor.run(tool_name, tool_input)
    ├── (loop back to reason until done)
    └── END → response + MemoryManager.add(turn) async
```

---

## YAML Configuration Schema (Canonical Example)

```yaml
# agents/research-agent.yaml
name: research-agent
version: "1.0"
description: "Specialist in finding and synthesizing research information"

model:
  provider: claude           # claude | openai | gemini | ollama
  model_id: claude-3-5-sonnet-20241022
  temperature: 0.3
  max_tokens: 4096

system_prompt: |
  You are a research specialist. Your role is to find accurate,
  up-to-date information and synthesize it clearly.
  Always cite your sources.

tools:
  - web_search
  - calculator
  - file_reader

memory:
  strategy: conversation     # conversation | episodic | none
  top_k: 5
  ttl_days: 30              # optional: memory expiry

agent:
  max_iterations: 15
  timeout_seconds: 120
  verbose: false
```

---

## LLM Provider Abstraction Layer Design

### Interface Contract

```python
# providers/base.py
from abc import ABC, abstractmethod
from langchain_core.language_models import BaseChatModel

class LLMProviderConfig:
    provider: str          # "claude" | "openai" | "gemini" | "ollama"
    model_id: str          # provider-specific model string
    temperature: float
    max_tokens: int
    api_key_env: str       # env var name, NOT the actual key

class LLMResolver:
    """Maps provider config to a LangChain BaseChatModel instance."""

    PROVIDER_MAP = {
        "claude":  "providers.anthropic.AnthropicProvider",
        "openai":  "providers.openai.OpenAIProvider",
        "gemini":  "providers.gemini.GeminiProvider",
        "ollama":  "providers.ollama.OllamaProvider",
    }

    def resolve(self, config: LLMProviderConfig) -> BaseChatModel:
        provider_class = self._load_provider(config.provider)
        return provider_class.build(config)
```

### Why LangChain BaseChatModel as the Abstraction

**Confidence: HIGH** — LangChain's `BaseChatModel` is the proven abstraction boundary used by LangGraph internally. All four providers (Anthropic, OpenAI, Gemini, Ollama) have official `langchain_*` packages that implement this interface. This means:

1. LangGraph's tool-binding mechanism (`llm.bind_tools(tools)`) works identically across all providers.
2. Streaming, async, and retry behavior are unified.
3. No custom adapter code needed — just instantiate the right LangChain class with the right params.

### Provider Package Map

| Provider | Config `provider` value | Python Package | LangChain Class |
|----------|------------------------|----------------|-----------------|
| Anthropic Claude | `"claude"` | `langchain-anthropic` | `ChatAnthropic` |
| OpenAI | `"openai"` | `langchain-openai` | `ChatOpenAI` |
| Google Gemini | `"gemini"` | `langchain-google-genai` | `ChatGoogleGenerativeAI` |
| Ollama (local) | `"ollama"` | `langchain-community` | `ChatOllama` |

### Key Design Rule: API Keys Never in YAML

The YAML config specifies the *env var name* (`api_key_env: ANTHROPIC_API_KEY`), not the key value. `LLMResolver` reads `os.environ[config.api_key_env]`. This keeps secrets out of config files entirely.

---

## Memory Injection Architecture (mem0 + LangGraph)

### mem0 Core Concepts

**Confidence: MEDIUM** — Based on training knowledge of mem0 v1.x. Verify against `mem0ai` package docs before implementation.

mem0 provides:
- **Vector storage** of memories (automatically embeds text)
- **Automatic extraction** of facts/events from conversation turns
- **Search by semantic similarity** to a query
- **User-scoped** storage (memories partitioned by `user_id`)

### Integration Points in LangGraph Graph

```
Graph Node: inject_memory
─────────────────────────
Input:  state["messages"][-1].content  (current user message)
        state["user_id"]
        state["system_prompt_template"]

Process:
  memories = mem0_client.search(
    query=user_message,
    user_id=user_id,
    limit=top_k  # from AgentDefinition.memory.top_k
  )
  memory_block = format_memories(memories)
  state["system_prompt"] = system_prompt_template + "\n\n" + memory_block

Output: updated state with enriched system_prompt
```

```
Graph Node: store_memory (runs AFTER final response)
──────────────────────────────────────────────────────
Input:  full conversation turn (user message + agent response)
        user_id

Process:
  mem0_client.add(
    messages=[
      {"role": "user",      "content": user_message},
      {"role": "assistant", "content": agent_response}
    ],
    user_id=user_id
  )
  # mem0 automatically extracts and vectorizes relevant facts

Output: side effect only (memory stored async)
```

### Memory Strategy Mapping

| YAML `strategy` | mem0 Behavior | Use Case |
|-----------------|---------------|---------|
| `conversation` | Store/retrieve full conversational context | General chat agents |
| `episodic` | Extract structured facts/events only | Task-oriented agents |
| `none` | Skip all mem0 operations | Stateless agents |

### State Schema for Memory-Aware Agents

```python
from typing import TypedDict, Annotated
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages

class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    user_id: str
    session_id: str
    system_prompt: str           # enriched at runtime with memories
    system_prompt_template: str  # base template from YAML (immutable)
    memory_context: str          # formatted memory block for debugging
    iteration_count: int
```

### mem0 Initialization

```python
# mem0 requires a vector store backend
# For v1 (local dev): in-memory or qdrant_local
# For v1+ (persistent): qdrant or pgvector

from mem0 import Memory

mem0_config = {
    "vector_store": {
        "provider": "qdrant",
        "config": {
            "collection_name": "eeagentforge_memories",
            "host": "localhost",
            "port": 6333,
        }
    },
    "llm": {
        "provider": "openai",   # mem0 uses LLM for extraction
        "config": {
            "model": "gpt-4o-mini",
            "api_key": os.environ["OPENAI_API_KEY"]
        }
    }
}

memory_manager = Memory.from_config(mem0_config)
```

**Critical nuance:** mem0 itself needs an LLM to extract structured memories from raw text. This LLM can be different from the agent's conversation LLM. For v1, use a cheap model (GPT-4o-mini or a local Ollama model) for extraction to minimize cost.

---

## Anti-Patterns to Avoid

### Anti-Pattern 1: Provider SDK Leaking into Agent Logic

**What:** Importing `anthropic` or `openai` directly inside `agent_graph.py` or anywhere outside `providers/`.

**Why bad:** Breaks provider decoupling. Any provider change requires touching the core graph logic.

**Instead:** LangGraph nodes receive a `BaseChatModel` instance. They call `llm.invoke(messages)`. They never know which provider they're talking to.

---

### Anti-Pattern 2: Monolithic AgentFactory

**What:** One `build()` method that does YAML parsing + LLM init + tool loading + graph construction in a single 300-line function.

**Why bad:** Untestable, hard to extend, impossible to mock individual stages.

**Instead:** Config Layer, Factory, and Runtime are separate modules with explicit interfaces. `AgentFactory.build()` is a thin orchestrator that calls specialized builders.

---

### Anti-Pattern 3: Synchronous Memory Operations in the Hot Path

**What:** Calling `mem0_client.add()` (memory storage) inside the main request-response cycle, blocking the API response.

**Why bad:** Memory storage is slow (embedding + vector write). This adds 500ms–2s to every agent response unnecessarily.

**Instead:** Fire `store_memory` as a background task using FastAPI's `BackgroundTasks`. The user gets their response immediately; memory is stored asynchronously.

---

### Anti-Pattern 4: YAML as the Runtime Storage Format

**What:** Persisting session state or conversation history back into YAML files.

**Why bad:** YAML is a config format, not a database. Concurrent writes corrupt files. It doesn't scale.

**Instead:** YAML is read-only config. Runtime state lives in LangGraph's checkpointer (in-memory `MemorySaver` for v1, SQLite or Postgres for production). Memories live in mem0's vector store.

---

### Anti-Pattern 5: Reinventing the ReAct Loop

**What:** Building a custom `while tool_calls: execute_tools()` loop instead of using LangGraph's graph.

**Why bad:** Misses LangGraph's checkpointing, streaming, interruption, and state management benefits. PROJECT.md explicitly chose LangGraph for this reason.

**Instead:** Define the loop as a LangGraph `StateGraph` with conditional edges. This gets checkpointing and resumption for free.

---

## Scalability Considerations

| Concern | v1 (dev/demo) | v1+ (small team) | v2+ (production) |
|---------|---------------|------------------|------------------|
| Session persistence | `MemorySaver` (in-memory, lost on restart) | SQLite checkpointer | PostgreSQL checkpointer |
| Memory vector store | Qdrant local | Qdrant local | Qdrant cloud or pgvector |
| Concurrent agents | Single process FastAPI | Gunicorn multi-worker | Kubernetes + Redis pub/sub |
| API auth | None (local only) | API key header | OAuth2 / JWT |
| Config storage | Local YAML files | Git-backed YAML | DB-backed with UI editing |

---

## Suggested Build Order

This order respects hard dependencies: nothing can be built before what it depends on.

### Phase 1: Config Foundation
Build before everything else. All other layers consume `AgentDefinition`.

1. `AgentDefinition` Pydantic model (the shared data contract)
2. `YAMLLoader` + `ConfigValidator` (parse YAML → `AgentDefinition`)
3. Unit tests for valid + invalid configs

**Why first:** Every other component depends on `AgentDefinition`. Getting the schema right early prevents cascading refactors.

---

### Phase 2: LLM Provider Abstraction
Build second. The Agent Factory needs it. Testable in isolation.

4. `BaseLLMProvider` interface
5. `AnthropicProvider` (Claude — the default, highest priority)
6. `LLMResolver` (maps provider string → instance)
7. Integration tests: send a real message through each provider

**Why second:** Factory can't build agents without LLMs. Claude-first matches the project's stated default.

---

### Phase 3: Core Agent Runtime
Build third. The heart of the system.

8. `AgentState` TypedDict
9. `AgentGraph` (LangGraph StateGraph with reason + act + loop)
10. `ToolBase` abstract class + 1-2 builtin tools
11. End-to-end test: one hardcoded agent runs a full ReAct loop

**Why third:** Validates that the LangGraph graph works before layering factory and memory on top.

---

### Phase 4: Memory Integration
Build fourth. Requires working agent loop to integrate with.

12. `MemoryManager` wrapping mem0
13. `inject_memory` and `store_memory` nodes added to graph
14. Memory strategy configuration wired through `AgentDefinition`
15. Test: agent remembers information from previous turns

**Why fourth:** Memory integration is the highest-complexity step. Isolating it after the core loop is stable makes debugging easier.

---

### Phase 5: Agent Factory + Registry
Build fifth. Assembles all previous components.

16. `AgentFactory.build()` orchestrator
17. `AgentRegistry` (agent name → prototype)
18. `SessionManager` (session_id → active graph + thread_id)
19. Factory test: YAML → working agent end-to-end

**Why fifth:** Can only be built after all components it assembles exist.

---

### Phase 6: FastAPI API Layer
Build sixth. Exposes the factory as an HTTP service.

20. FastAPI app setup, routers, schemas
21. `/agents`, `/sessions`, `/sessions/{id}/chat` endpoints
22. Background task for async memory storage
23. API integration tests

**Why sixth:** Depends on Session Manager and Agent Registry.

---

### Phase 7: Additional Providers + Tools
Build seventh. Extends breadth without blocking depth.

24. `OpenAIProvider`, `GeminiProvider`, `OllamaProvider`
25. Additional builtin tools (web search, file reader)
26. Hot-reload YAML endpoint
27. Integration test: same YAML runs on Claude + OpenAI

---

### Phase 8: Web UI
Build last. Frontend requires a complete, stable API to call.

28. Agent list view
29. Chat interface (connect to `/sessions/{id}/chat`)
30. Config editor (inline YAML editing + reload)
31. Session history view

**Why last:** No business logic, pure presentation. API stability is a prerequisite.

---

## Component Dependency Map

```
Config Layer
    ↓
LLM Provider Abstraction ← (independent, testable standalone)
    ↓
Agent Runtime (needs: Config Layer shape, LLM Provider)
    ↓
Memory Integration (needs: Agent Runtime)
    ↓
Tool Executor (needs: Agent Runtime shape — can build in parallel with Memory)
    ↓
Agent Factory (needs: all above)
    ↓
Session Manager (needs: Agent Factory)
    ↓
FastAPI API Layer (needs: Session Manager, Agent Registry)
    ↓
Web UI (needs: FastAPI API Layer)
```

---

## Sources

- LangGraph documentation (langgraph concept guide, state graph patterns) — MEDIUM confidence (training knowledge, verify against current docs)
- mem0 documentation (mem0.ai/overview, memory integration patterns) — MEDIUM confidence (training knowledge through mid-2025)
- FastAPI documentation (session management, background tasks) — HIGH confidence (stable API)
- LangChain BaseChatModel abstraction (langchain-core) — HIGH confidence (stable, well-documented interface)
- Agent factory design patterns (GoF Factory Pattern applied to LLM agents) — HIGH confidence (general software architecture)
- ReAct agent loop pattern (Yao et al., 2022) — HIGH confidence (foundational, well-established)

**Verification required before Phase 3 implementation:**
- Confirm current mem0 SDK API (`Memory.from_config` signature, `search`/`add` parameters)
- Confirm current LangGraph `StateGraph` checkpoint API (`MemorySaver` usage, `thread_id` config)
- Confirm `langchain-anthropic`, `langchain-google-genai` package names and current versions
