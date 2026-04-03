# Technology Stack

**Project:** eeAgentForge
**Researched:** 2026-03-31
**Research confidence:** HIGH (versions verified via PyPI JSON API, direct HTTP to pypi.org)

---

## Recommended Stack

### Core Orchestration

| Technology | Version | Purpose | Why |
|------------|---------|---------|-----|
| langgraph | ^1.1.4 | Agent state graph, ReAct loop, multi-node orchestration | 1.x is the current stable release (NOT 0.6.x which older pip indexes return). 1.x introduced cleaner state management, a revised `.compile(checkpointer=...)` API, and LangGraph Cloud compatibility. Always pin 1.x. |
| langchain-core | ^0.3.83 | Base abstractions: Runnable, BaseChatModel, ToolCall | The mandatory runtime layer shared by all `langchain-*` provider packages. Import `BaseChatModel` from here for provider-agnostic type hints in the factory. |
| langchain | ^0.3.28 | Tool wrappers, LCEL glue | Only needed for tool helpers. Avoid `langchain.llms.*` (legacy text-completion classes). Use `langchain_core.language_models.chat_models.BaseChatModel` for typing. |
| langgraph-checkpoint-sqlite | ^2.0.11 | Conversation state persistence | SQLite checkpointer with async support. Required for multi-turn sessions, `interrupt` (human-in-the-loop), and session resume. Zero infrastructure for v1. |

### LLM Provider Layer (Pluggable)

| Technology | Version | Purpose | Why |
|------------|---------|---------|-----|
| langchain-anthropic | ^0.3.22 | Claude 3.x / Claude 4 provider | Native `tool_use` support, streaming, extended thinking. Default provider for eeAgentForge. |
| langchain-openai | ^0.3.35 | GPT-4o, o3, o4 provider | Best-in-class structured outputs (JSON mode), most widely tested with LangGraph. |
| langchain-google-genai | ^2.1.12 | Gemini 2.0/2.5 provider | Use for Gemini backends. Requires `google-generativeai` as a peer dep. |
| langchain-ollama | current | Ollama local model provider | The LangChain-native Ollama integration. Do NOT use the `ollama` PyPI package (0.6.1) — it is the Ollama Python SDK with no LangChain compatibility. `langchain-ollama` implements `BaseChatModel` properly. |

**LLM abstraction decision — `langchain-*` provider packages over litellm:**

All four target providers (Claude, OpenAI, Gemini, Ollama) have maintained `langchain-*` packages that implement `BaseChatModel` natively. This means:

- They plug into LangGraph's `ToolNode`, `StateGraph`, and streaming APIs without an adapter.
- LangGraph's checkpoint serialization handles `AIMessage` / `ToolMessage` objects that these packages produce.
- The factory `get_llm(config)` function returns a `BaseChatModel` — no wrapper needed.

litellm (^1.83.0) is powerful for unified provider access outside LangGraph (proxy server, cost tracking, retry/fallback). With LangGraph, `ChatLiteLLM` adds an extra indirection layer that can misalign with new LangGraph streaming events. **Use `langchain-*` packages. Add litellm only if a future provider has no official `langchain-*` package.**

### Memory Layer

| Technology | Version | Purpose | Why |
|------------|---------|---------|-----|
| mem0ai | ^1.0.9 | Automatic memory extraction, vector storage, semantic recall | mem0 runs the full memory pipeline: extract facts from conversation turns with an LLM, embed them, store in a vector backend, retrieve relevant memories for context injection. The 1.0.x release stabilized the API surface (0.1.x had breaking changes every minor version). |
| chromadb | ^1.5.5 | Default local vector store for mem0 | mem0's recommended local backend. File-based, zero infrastructure. ChromaDB 1.x has a stable client API. |
| qdrant-client | ^1.16.1 | Production vector store (v2+ swap-in) | When ChromaDB's in-process model becomes a bottleneck, Qdrant is the drop-in upgrade. mem0 supports Qdrant natively. Include as a dependency early so the swap is a single config-line change. |

**mem0 integration pattern:**

```python
from mem0 import Memory

# Memory is initialized per-agent using values from the YAML config
config = {
    "vector_store": {
        "provider": "chroma",    # or "qdrant" — driven by YAML
        "config": {
            "collection_name": agent_id,
            "path": "./data/memory"
        }
    },
    "llm": {
        # mem0 uses this LLM to EXTRACT memories from conversation turns.
        # This is SEPARATE from the agent's reasoning LLM.
        # Use a cheap/fast model here.
        "provider": "anthropic",
        "config": {
            "model": "claude-3-haiku-20240307",
            "api_key": os.environ["ANTHROPIC_API_KEY"]
        }
    },
    "embedder": {
        "provider": "openai",    # or "huggingface" for fully local
        "config": {"model": "text-embedding-3-small"}
    }
}
memory = Memory.from_config(config)

# In the LangGraph node (before calling LLM):
relevant = memory.search(query=user_message, user_id=session_id, limit=5)
context = "\n".join([m["memory"] for m in relevant])

# After the turn completes:
memory.add(
    messages=[{"role": "user", "content": msg}, {"role": "assistant", "content": reply}],
    user_id=session_id
)
```

**Critical mem0 constraint:** mem0 needs its own LLM to extract memories — this is a SEPARATE model from the agent's reasoning LLM. For fully local setups (Ollama), configure mem0's `llm.provider` to `ollama`. For hybrid setups (Ollama agent + cloud embeddings), two API configs coexist. The YAML schema must distinguish `agent.model` from `memory.extraction_model` and `memory.embedder`.

### State Persistence (LangGraph Checkpointing)

| Technology | Version | Purpose | Why |
|------------|---------|---------|-----|
| langgraph-checkpoint-sqlite | ^2.0.11 | Conversation state persistence for v1 | `AsyncSqliteSaver` writes full graph state after every node execution. Enables multi-turn sessions and `interrupt`. Zero infrastructure — SQLite is stdlib. |
| redis | ^7.0.1 | Production session store (v2+) | For multi-agent concurrent sessions. Not needed in v1 single-user scope. Install when upgrading to production. |

### API Layer

| Technology | Version | Purpose | Why |
|------------|---------|---------|-----|
| fastapi | ^0.135.2 | REST API and WebSocket endpoints | FastAPI's async-native design (`async def` routes) pairs directly with LangGraph's `.astream()` and `.astream_events()`. Pydantic v2 integration is built-in. Use for the agent factory API: create, configure, list, chat. |
| uvicorn | ^0.42.0 | ASGI server | Standard FastAPI runner. Use `uvicorn[standard]` for `uvloop` on Linux/Mac (significant async performance gain). |
| pydantic | ^2.12.5 | Data validation, config models, request/response schemas | Pydantic v2 is the current standard. Use for YAML-to-Python config parsing (`model_validate`) and FastAPI request/response validation. |
| pydantic-settings | ^2.11.0 | Environment variable management | Load API keys from `.env` and environment. `BaseSettings` subclasses provide typed env var access with validation. Wraps `python-dotenv` internally. |
| python-multipart | ^0.0.20 | Multipart form data for FastAPI | Required for file upload endpoints if agent tools include document ingestion. |
| websockets | ^15.0.1 | WebSocket support | Peer dependency for FastAPI WebSocket endpoints. LangGraph streaming over WebSocket for the chat UI. |

### Configuration System

| Technology | Version | Purpose | Why |
|------------|---------|---------|-----|
| PyYAML | ^6.0.3 | YAML config file parsing | Battle-tested, zero dependencies beyond a C extension. Always use `yaml.safe_load()` — never `yaml.load()`. Parse immediately into a Pydantic `AgentConfig` model. |
| pydantic | ^2.12.5 | YAML schema validation | Every loaded YAML is validated through an `AgentConfig` Pydantic model before any runtime code touches the values. Early validation gives line-level errors rather than runtime failures deep in the agent loop. |

**YAML config design contract:**

```yaml
agent_id: research-agent-v1
name: "Research Agent"

model:
  provider: anthropic            # anthropic | openai | google | ollama
  model_id: claude-3-5-sonnet-20241022
  temperature: 0.7
  max_tokens: 4096

memory:
  enabled: true
  vector_store: chroma           # chroma | qdrant
  extraction_model:              # LLM used by mem0 to extract memories
    provider: anthropic
    model_id: claude-3-haiku-20240307
  embedder:
    provider: openai             # openai | huggingface
    model_id: text-embedding-3-small

system_prompt: |
  You are a research agent specialized in...

tools:
  - web_search
  - code_interpreter

checkpointing:
  enabled: true
  backend: sqlite                # sqlite | redis
```

### Web UI (Management Interface)

| Technology | Version | Purpose | Why |
|------------|---------|---------|-----|
| React | ^19.x | Agent management UI | React 19 concurrent features (Suspense, transitions) suit streaming chat. Stable as of early 2026. |
| Vite | ^6.x | Build tooling | Fastest bundler for React dev. Native ESM, HMR in milliseconds. |
| Tailwind CSS | ^4.x | Styling | Tailwind 4 ships with a Vite plugin, eliminating PostCSS config. Zero-runtime, utility-first. |
| shadcn/ui | current | Component primitives | Un-opinionated accessible components on top of Tailwind. Components are copied into the project — not an npm dependency. Use for forms, dialogs, and the agent config panel. |

**WebSocket for streaming:** FastAPI exposes `/ws/chat/{agent_id}`. The React UI connects via WebSocket and renders streamed tokens. LangGraph's `.astream_events()` maps directly to WebSocket `send()` calls per token. Do NOT use SSE (Server-Sent Events) — WebSocket is bidirectional, required for `interrupt` and human-in-the-loop patterns.

**Static file serving:** For v1, serve the React build as FastAPI `StaticFiles`. No separate frontend server needed.

### Python Runtime

| Technology | Version | Purpose | Why |
|------------|---------|---------|-----|
| Python | ^3.11 | Runtime | LangGraph 1.x minimum is Python 3.11. `asyncio.TaskGroup` (3.11+) simplifies parallel node execution. 3.12 also fully supported. Avoid 3.13 — some C-extension packages (chromadb, numpy) have limited 3.13 wheels. Avoid 3.9 (macOS system Python) — missing `asyncio.TaskGroup` and too old for Pydantic v2 performance. |
| uv | latest | Package management | Replaces pip+venv. 10-100x faster dependency resolution. `uv.lock` for reproducible installs. `uv run` to launch processes. Standard for new Python projects in 2026. |

---

## Alternatives Considered

| Category | Recommended | Alternative | Why Not |
|----------|-------------|-------------|---------|
| Orchestration | LangGraph 1.x | AutoGen (Microsoft) | AutoGen imposes opinionated multi-agent messaging patterns that conflict with factory-style configuration. No pluggable checkpoint API. |
| Orchestration | LangGraph 1.x | CrewAI | Wraps LangChain but abstracts away state graph control. You lose the checkpoint API and cannot implement custom node patterns. |
| Orchestration | LangGraph 1.x | Pydantic AI | Promising but 0.x alpha stability as of early 2026. No production checkpointing. |
| LLM abstraction | langchain-* providers | litellm | See decision section above. litellm is correct for non-LangGraph use. With LangGraph, it adds indirection without benefit. |
| Memory | mem0 | LangGraph MemorySaver | `MemorySaver` only stores raw message history — no semantic extraction, no relevance ranking. Building custom vector memory duplicates what mem0 provides. |
| Memory | mem0 | Custom vector store | Building extraction + embedding + retrieval from scratch is 200+ lines of fragile code that mem0 provides in 10 lines of config. |
| Vector store (dev) | ChromaDB | Pinecone, Weaviate | Pinecone and Weaviate require accounts and network calls. Wrong for a local-first v1. |
| Vector store (dev) | ChromaDB | pgvector | Requires PostgreSQL. Overkill for v1. |
| Config format | YAML | TOML | TOML lacks multi-line string support for system prompts. |
| Config format | YAML | JSON | JSON has no comments. Configs become unreadable. |
| Config format | YAML | Python DSL | Requires code changes to configure agents — defeats the "config-only" goal. |
| API framework | FastAPI | Flask | Flask is sync-first. Requires threading hacks for LangGraph streaming. |
| API framework | FastAPI | Django | Too heavyweight for an API-only backend. Excessive ORM/admin overhead. |
| State persistence (dev) | SQLite | PostgreSQL | Requires a running server. Wrong for v1 zero-infrastructure goal. |
| Python env | uv | Poetry | Poetry has slow dependency resolution. uv is 10-100x faster. |
| Python env | uv | pip-tools | Lacks a lock file mechanism. |

---

## What NOT to Use

| Library / Pattern | Why to Avoid |
|-------------------|-------------|
| `langchain.llms.*` (legacy) | Deprecated in langchain 0.3+. These are sync-only text-completion classes (not chat). Always use `langchain_core.language_models.chat_models.BaseChatModel` and `langchain-*` provider packages. |
| `ConversationBufferMemory`, `ConversationSummaryMemory` | LangChain 0.x memory classes. Replaced by LangGraph checkpointing + mem0. Using both causes double-storage and state divergence bugs. |
| `AgentExecutor` | LangChain's legacy agent runner. Cannot checkpoint, cannot interrupt, no streaming. LangGraph `StateGraph` is the 2026 replacement. Never mix with LangGraph code. |
| `LLMChain` | Legacy. Use LCEL (`prompt | llm | parser`) or a LangGraph node function. |
| `openai` SDK directly inside LangGraph nodes | Bypasses the `BaseChatModel` contract, breaking LangGraph streaming, tool_call tracking, and checkpoint serialization. Use `langchain-openai` inside the graph. The raw `openai` SDK (2.30.0) is only appropriate for out-of-graph tooling (e.g., generating embeddings for mem0). |
| `llama-index` for agent memory | LlamaIndex is a document RAG framework, not a conversational memory system. Use mem0 for agent memory. Use LlamaIndex only if a specific agent TOOL needs document RAG (and only inside the tool, not the memory layer). |
| `yaml.load()` (unsafe) | Use `yaml.safe_load()` always. `yaml.load()` with default Loader is a code execution vulnerability when processing user-provided config files. |
| LangGraph 0.x | The 0.6.x series is legacy. 1.x introduced breaking API changes for graph compilation. Do not follow 0.x tutorials or mix 0.x code patterns with 1.x. The `pip3 index` command on older pip versions may erroneously show 0.6.11 as "latest" — always check PyPI JSON API. |
| `sqlite3` directly for LangGraph state | LangGraph's `AsyncSqliteSaver` (from `langgraph-checkpoint-sqlite`) manages schema, migrations, and async safety. Rolling a custom SQLite checkpoint store breaks checkpoint serialization. |
| Separate FastAPI server + React dev server in production | For v1, serve the React build as FastAPI `StaticFiles`. Two-server setups add CORS configuration complexity without benefit in single-user v1. |

---

## Installation

```bash
# Initialize project with uv (Python 3.11+)
uv init eeagentforge --python 3.11
cd eeagentforge

# Core framework
uv add "langgraph>=1.1.4"
uv add "langchain>=0.3.28"
uv add "langchain-core>=0.3.83"
uv add "langgraph-checkpoint-sqlite>=2.0.11"

# LLM providers (all four targets)
uv add "langchain-anthropic>=0.3.22"
uv add "langchain-openai>=0.3.35"
uv add "langchain-google-genai>=2.1.12"
uv add "langchain-ollama"         # verify current version at install time

# Memory
uv add "mem0ai>=1.0.9"
uv add "chromadb>=1.5.5"

# API layer
uv add "fastapi>=0.135.2"
uv add "uvicorn[standard]>=0.42.0"
uv add "pydantic>=2.12.5"
uv add "pydantic-settings>=2.11.0"
uv add "python-multipart>=0.0.20"
uv add "websockets>=15.0.1"

# Config
uv add "PyYAML>=6.0.3"

# Dev dependencies
uv add --dev pytest pytest-asyncio httpx mypy ruff

# Future production additions — install later when scaling
# uv add "qdrant-client>=1.16.1"
# uv add "redis>=7.0.1"
```

---

## Confidence Assessment

| Decision | Confidence | Evidence Source |
|----------|------------|----------------|
| LangGraph 1.1.4 as current release | HIGH | PyPI JSON API via Python `urllib.request`, confirmed 1.x series exists and 1.1.4 is `info.version` |
| LangGraph 1.x vs 0.x guidance | HIGH | PyPI release list confirms both series exist; 1.x is the `info.version` (latest stable) |
| mem0ai 1.0.9 | HIGH | `pip3 index versions` confirmed; 1.0.x series recent |
| litellm 1.83.0 version | HIGH | PyPI JSON API via curl |
| fastapi 0.135.2 version | HIGH | PyPI JSON API via curl |
| langchain-* package versions | HIGH | `pip3 index versions` confirmed: langchain 0.3.28, langchain-core 0.3.83, langchain-anthropic 0.3.22, langchain-openai 0.3.35, langchain-google-genai 2.1.12 |
| pydantic 2.12.5 | HIGH | `pip3 index versions` confirmed |
| chromadb 1.5.5, qdrant-client 1.16.1 | HIGH | `pip3 index versions` confirmed |
| litellm vs langchain-* architecture decision | MEDIUM | Training data pattern (LangGraph 1.x + langchain-* native integration); verify `ChatLiteLLM` compatibility with LangGraph 1.x streaming APIs if litellm is later considered |
| mem0 `Memory.from_config()` API | MEDIUM | Training data from mem0 0.1.x docs; verify the 1.0.x API surface has not changed this method signature before implementation |
| React 19 / Vite 6 / Tailwind 4 versions | MEDIUM | Training data; verify against npm registry at UI implementation time |
| `langchain-ollama` package name | MEDIUM | Training data; pip3 index didn't resolve it in this session — verify current version on PyPI before installing |

---

## Sources

- PyPI JSON API (`https://pypi.org/pypi/{package}/json`) via Python `urllib.request` — primary version verification
- `pip3 index versions {package}` — secondary verification (note: this machine runs pip 21.2.4 against a restricted index; langgraph showed 0.6.11 but PyPI JSON API confirmed 1.1.4 as current stable)
- Training data (knowledge cutoff 2024) — architecture patterns, LangGraph 1.x API design, mem0 integration, langchain-* provider ecosystem
