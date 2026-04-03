# Phase 4: Memory Integration - Research

**Researched:** 2026-04-02
**Domain:** mem0 persistent memory + LangGraph async integration + structured output
**Confidence:** HIGH

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

**D-01:** A "session" equals exactly one `arun()` call. The caller manages conversation history by passing the full messages list to each `arun()` call.

**D-02:** MEMORY-01 (keep full conversation history within a session) is already satisfied by Phase 3's existing runtime — no new infrastructure needed.

**D-03:** `session_only` strategy = no mem0 involvement at all. Only the message list passed to `arun()` is used. mem0 is only activated for `persistent` strategy.

**D-04:** Phase 5 (Agent Factory + Session Manager) is explicitly designed to introduce session_id and checkpointer. Phase 4 must not do Phase 5's job early.

**D-05:** Only `persistent` strategy agents call mem0. On each `arun()` turn:
  1. `memory.search(query=user_message, agent_id=definition.agent_id, limit=top_k)` — retrieve
  2. Build memory SystemMessage block and inject before LLM call
  3. After LLM response, `memory.add(messages=turn_messages, agent_id=definition.agent_id)` — store

**D-06:** Agent memories are scoped by `definition.agent_id` (the YAML `agent_id` field). Each agent has its own isolated memory namespace in mem0. Different agents never share memories.

**D-07:** Token budget is enforced by `top_k` limit on the mem0 `search()` call. Default: `top_k=5`.

**D-08:** mem0's search already ranks by relevance — top_k=5 returns the 5 most relevant memories. No tiktoken dependency, no character counting.

**D-09:** `top_k` is a module-level constant in the memory module (not YAML-configurable in v1).

**D-10:** Retrieved memories are injected as a separate `SystemMessage` immediately after the agent's main `system_prompt` SystemMessage.

**D-11:** Format of the injected SystemMessage:
```
Relevant memories:
- <memory_text_1>
- <memory_text_2>
...
```

**D-12:** If no memories are retrieved (new agent or no relevant history), the memory SystemMessage is omitted entirely — the LLM receives only the original system_prompt.

**D-13:** When `memory.strategy == "none"`, `reason_node` skips all mem0 calls entirely. No memory SystemMessage is added.

**D-14:** Implementation: a simple `if strategy == "persistent": ...` guard in `reason_node`. `session_only` and `none` both skip mem0 — only `persistent` triggers mem0 search/add.

**D-15:** `output_schema` parameter in `arun()` is now fully implemented (not a stub).

**D-16:** Implementation: ReAct loop runs normally. After `final_answer` is extracted, if `output_schema is not None`, call `llm.with_structured_output(output_schema).invoke(...)` with the final_answer as input.

**D-17:** The structured extraction is a single post-processing LLM call — it does NOT affect tool calling, memory injection, or StepLog generation.

**D-18:** Return type when `output_schema` is set: `(structured_result: Any, logs: list[StepLog])`. When `output_schema` is `None` (default), return type is unchanged: `(str, list[StepLog])`.

**In scope:** mem0 integration in `reason_node`, agent_id isolation, token budget via top_k, session_only semantics clarification, RUNTIME-04 structured output (post-ReAct extraction step).

**Out of scope:** LangGraph checkpointer / session_id management (Phase 5), SSE streaming of memories (Phase 6), additional LLM providers (Phase 7).

### Claude's Discretion

- mem0 `Memory()` instantiation pattern (constructor args vs `from_config()`)
- Exact mem0 API call signatures (`user_id` vs `agent_id` param names — researcher must verify)
- How to handle mem0 search failures gracefully (log error, return no memories, continue execution)
- Whether memory module lives in `eeagentforge/memory/` or as a helper in `eeagentforge/runtime/`
- LangGraph checkpointer is NOT added in Phase 4 (that is Phase 5 work)

### Deferred Ideas (OUT OF SCOPE)

- `top_k` as YAML-configurable field — promote to `AgentDefinition.memory.top_k` in Phase 5+
- LangGraph SQLite checkpointer + session_id for multi-call sessions — Phase 5 responsibility
- Memory management UI (view/delete agent memories) — Phase 7
- `session_only` with within-session mem0 extraction — out of v1 scope entirely
- Async mem0 client migration — already available as `AsyncMemory`, but deferred migration path noted here
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| MEMORY-01 | Agent maintains full conversation history within a session (short-term memory) | Already satisfied by Phase 3 runtime — message list passed to `arun()` is the session history. No new code needed. |
| MEMORY-02 | `persistent` agents retrieve relevant memories across sessions via mem0 | `AsyncMemory.search(query, agent_id=..., limit=5)` in `reason_node` before LLM call. Verified API. |
| MEMORY-03 | Token budget enforced — no context window overflow | `limit=TOP_K` (default 5) on `search()` call. mem0 relevance ranking ensures only top matches returned. |
| MEMORY-04 | Each agent's memories isolated by `agent_id` — no cross-contamination | `agent_id=definition.agent_id` passed to both `search()` and `add()`. Confirmed: mem0 1.0.10 enforces isolation at storage level. |
| MEMORY-05 | `none` strategy agents receive zero memory context | `if strategy == "persistent"` guard in `reason_node`. Verified: skipping all mem0 calls when strategy != "persistent". |
| RUNTIME-04 | Structured output support via `output_schema` param | `llm.with_structured_output(schema).invoke(final_answer)` post-ReAct call in `arun()`. LangChain BaseChatModel API verified. |
</phase_requirements>

---

## Summary

Phase 4 adds mem0-backed persistent memory to the eeAgentForge runtime. The core change is in `reason_node` inside `nodes.py`: for agents with `memory.strategy == "persistent"`, the node calls `memory.search()` before invoking the LLM (to retrieve relevant memories) and `memory.add()` after the LLM responds (to store the turn). For agents with `memory.strategy == "none"` or `"session_only"`, all mem0 calls are skipped via a simple `if strategy == "persistent"` guard. The LangGraph graph structure (`graph.py`) and `AgentState` TypedDict are unchanged — all memory logic lives as closures inside `build_nodes()`.

Phase 4 also implements RUNTIME-04 (structured output): after the ReAct loop's final answer is extracted, if `output_schema is not None`, a single additional `llm.with_structured_output(schema).invoke(final_answer)` call produces a structured result. This post-processing step does not affect the ReAct loop, tool calls, memory injection, or StepLog generation.

**Critical blocker resolved:** The CONTEXT.md pre-Phase 4 blocker asked to verify `user_id` vs `agent_id` parameter names. This research confirms mem0 1.0.10 supports BOTH `user_id` and `agent_id` as first-class isolation parameters in both `search()` and `add()`. For eeAgentForge, use `agent_id=definition.agent_id` (matching the YAML `agent_id` field) to scope memories per agent instance.

**Primary recommendation:** Use `mem0.AsyncMemory` (native async, confirmed in mem0ai 1.0.10) rather than sync `mem0.Memory` wrapped in `run_in_executor`. Use qdrant as the vector store backend (`qdrant-client` 1.17.1 is already installed in the venv) with `path="/tmp/qdrant"` for v1 local file-based persistence — zero additional infrastructure required.

---

## Standard Stack

### Core (verified against installed packages in eeagentforge/.venv)

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| mem0ai | 1.0.10 | Persistent memory: extract facts from conversation turns, embed, store, retrieve by semantic similarity | Only library that provides full extraction+embedding+retrieval pipeline in ~10 lines of config. AsyncMemory ships natively. |
| qdrant-client | 1.17.1 (installed) | Vector store backend for mem0 — local file-based, no server | Already installed. `path="/tmp/qdrant"` mode uses local files, zero infra. |
| langchain-core | already installed | `BaseChatModel.with_structured_output()` for RUNTIME-04 | Built into the existing LangChain stack; no new dependency. |

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| chromadb | 1.5.5 (not yet installed) | Alternative local vector store for mem0 | ChromaDB requires `path` **and** `host/port` or `api_key` — ChromaDbConfig validator enforces this. Use qdrant instead for v1 (simpler config). |
| pytest-asyncio | already installed | Async test support | All memory tests use `async def` patterns. |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| `AsyncMemory` | `Memory` + `asyncio.get_event_loop().run_in_executor()` | run_in_executor works but adds thread-pool overhead and blocks the event loop during CPU-bound extraction. AsyncMemory is cleaner. |
| qdrant local path | chromadb local path | ChromaDbConfig requires either cloud credentials or `host`+`port` OR `path`. Qdrant's path-only mode is simpler for v1. |
| `llm.with_structured_output(schema).invoke()` | Manual JSON parse from LLM string output | Manual parsing is fragile — provider format differences break it. `with_structured_output` is the LangChain standard. |

### Installation

```bash
# mem0ai already added via uv in research session — qdrant-client already present
cd eeagentforge
uv add "mem0ai>=1.0.9"
# chromadb NOT needed for v1 — qdrant used instead
```

**Version verification (run during research 2026-04-02):**
```
mem0ai: 1.0.10 (PyPI JSON API)
chromadb: 1.5.5 (PyPI JSON API) — NOT installing, using qdrant
qdrant-client: 1.17.1 (already in uv.lock)
```

---

## Architecture Patterns

### Recommended Project Structure (new files only)

```
eeagentforge/
├── memory/
│   ├── __init__.py          # exports: build_memory, TOP_K
│   └── manager.py           # get_memory(definition) -> AsyncMemory | None
└── runtime/
    ├── nodes.py             # MODIFIED: inject memory search/add into reason_node
    └── agent.py             # MODIFIED: implement output_schema post-processing
tests/
└── memory/
    ├── __init__.py
    ├── conftest.py          # mock_memory fixture (patches AsyncMemory.search/add)
    ├── test_memory_search.py  # MEMORY-02, MEMORY-04
    ├── test_memory_isolation.py  # MEMORY-04
    └── test_memory_none.py    # MEMORY-05
tests/runtime/
    └── test_structured_output.py  # RUNTIME-04
```

**Decision: `eeagentforge/memory/` (standalone module)** — mirrors the `providers/` pattern from Phase 2. The memory module is independently testable and follows the lazy-import + factory function pattern established by `get_llm()`.

### Pattern 1: AsyncMemory Factory (get_memory)

**What:** A factory function `get_memory(definition) -> AsyncMemory | None` that constructs an `AsyncMemory` instance from `AgentDefinition.memory` config, or returns `None` if strategy is not `persistent`.

**When to use:** Called once at `build_nodes()` time, captured as a closure. Mirrors the `get_llm(definition)` pattern from Phase 2.

```python
# eeagentforge/memory/manager.py
# Source: mem0 1.0.10 — inspected AsyncMemory.__init__ signature
import logging
from typing import Optional

from mem0 import AsyncMemory
from mem0.configs.base import MemoryConfig, VectorStoreConfig, LlmConfig, EmbedderConfig

from eeagentforge.config.models import AgentDefinition

logger = logging.getLogger(__name__)

TOP_K: int = 5  # module-level constant — D-09

_PROVIDER_MAP = {
    "anthropic/": "anthropic",
    "openai/":    "openai",
    "ollama/":    "ollama",
    "google/":    "google",
}


def _mem0_provider(model_string: Optional[str]) -> str:
    """Map AgentDefinition model string prefix to mem0 provider name."""
    if model_string is None:
        return "openai"  # mem0 default
    for prefix, provider in _PROVIDER_MAP.items():
        if model_string.startswith(prefix):
            return provider
    return "openai"


def get_memory(definition: AgentDefinition) -> Optional[AsyncMemory]:
    """Build an AsyncMemory instance from AgentDefinition, or None if not persistent.

    Returns None for strategy 'none' and 'session_only' — callers check for None.
    """
    if definition.memory.strategy != "persistent":
        return None

    mem_cfg = definition.memory

    # LLM for fact extraction — use agent's model provider if extraction_model not set
    extraction_provider = _mem0_provider(mem_cfg.extraction_model or definition.model)
    extraction_model_id = (mem_cfg.extraction_model or definition.model).split("/", 1)[1]

    # Embedder — default to openai (only supported embedder with zero extra deps)
    # If embedder field set, honor it; otherwise fall back to openai
    embedder_provider = _mem0_provider(mem_cfg.embedder) if mem_cfg.embedder else "openai"

    # Vector store: qdrant local path (already installed, zero infra)
    config = MemoryConfig(
        vector_store=VectorStoreConfig(
            provider="qdrant",
            config={
                "collection_name": f"eeagentforge_{definition.agent_id}",
                "path": "/tmp/qdrant",
                "on_disk": True,  # persist across process restarts
            },
        ),
        llm=LlmConfig(
            provider=extraction_provider,
            config={"model": extraction_model_id},
        ),
        embedder=EmbedderConfig(
            provider=embedder_provider,
            config={},
        ),
    )
    return AsyncMemory(config)
```

### Pattern 2: Memory Injection in reason_node

**What:** Before calling the LLM, retrieve top-k memories and inject as a `SystemMessage`. After the LLM responds (but only for the user-turn message, not tool observations), store the turn with `memory.add()`.

**When to use:** Only when `memory is not None` (i.e., strategy == "persistent"). Injected as a closure in `build_nodes()`.

```python
# eeagentforge/runtime/nodes.py — modified reason_node (relevant section)
# Source: inspected mem0 1.0.10 AsyncMemory.search/add signatures

from mem0.exceptions import MemoryError as Mem0Error

async def reason_node(state: AgentState) -> dict:
    # ... max_steps check unchanged ...

    # --- Memory injection (D-05, D-10, D-11, D-12, D-14) ---
    memory_messages: list = []
    if memory is not None:  # only when strategy == "persistent"
        user_content = ""
        for msg in state["messages"]:
            from langchain_core.messages import HumanMessage
            if isinstance(msg, HumanMessage):
                user_content = msg.content or ""
                break  # use first HumanMessage as search query

        if user_content:
            try:
                result = await memory.search(
                    query=user_content,
                    agent_id=agent_id,   # definition.agent_id
                    limit=TOP_K,
                )
                memories: list[dict] = result.get("results", [])
                if memories:
                    mem_text = "Relevant memories:\n" + "\n".join(
                        f"- {m['memory']}" for m in memories
                    )
                    memory_messages = [SystemMessage(content=mem_text)]
            except Mem0Error as exc:
                # D-discretion: log and continue — never crash the agent
                logger.warning("mem0 search failed, proceeding without memories: %s", exc)

    # Build full message list: [system_prompt, *memories, *conversation]
    all_messages = (
        [SystemMessage(content=system_prompt)]
        + memory_messages
        + list(state["messages"])
    )
    response: AIMessage = await llm_with_tools.ainvoke(all_messages)

    # ... StepLog construction unchanged ...

    # --- Store turn after LLM responds (D-05 step 3) ---
    if memory is not None and user_content:
        turn_messages = []
        # Find the first HumanMessage in state and the fresh_response
        for msg in state["messages"]:
            from langchain_core.messages import HumanMessage
            if isinstance(msg, HumanMessage):
                turn_messages.append({"role": "user", "content": msg.content or ""})
                break
        turn_messages.append({"role": "assistant", "content": fresh_response.content or ""})
        try:
            await memory.add(
                messages=turn_messages,
                agent_id=agent_id,
            )
        except Mem0Error as exc:
            logger.warning("mem0 add failed, memory not stored: %s", exc)

    return { ... }  # unchanged
```

### Pattern 3: build_nodes Signature Extension

**What:** `build_nodes()` accepts an optional `memory` parameter (AsyncMemory | None) and an `agent_id` string. Both are captured as closures inside `reason_node`.

```python
# eeagentforge/runtime/nodes.py
from typing import Optional
from mem0 import AsyncMemory  # lazy import via TYPE_CHECKING or direct

def build_nodes(
    llm: Any,
    tools: dict[str, BaseTool],
    definition: AgentDefinition,
    memory: Optional[Any] = None,   # AsyncMemory | None — Any avoids hard dep at import time
) -> tuple[Any, Any]:
    max_steps: int = definition.max_steps
    system_prompt: str = definition.system_prompt
    agent_id: str = definition.agent_id  # captured closure for mem0 isolation
    llm_with_tools = llm.bind_tools(list(tools.values()))
    # memory and agent_id captured as closures...
```

**IMPORTANT:** Use `Optional[Any]` (not `Optional[AsyncMemory]`) to avoid making mem0 a hard import-time dependency. This keeps tests that do not install mem0 clean. Use `TYPE_CHECKING` guard if type annotations are needed.

### Pattern 4: Structured Output Post-Processing (RUNTIME-04)

**What:** After `_extract_final_answer()` returns, if `output_schema is not None`, call `llm.with_structured_output(output_schema).invoke(final_answer_text)` to produce a structured result.

```python
# eeagentforge/runtime/agent.py — arun() method
# Source: langchain-core BaseChatModel.with_structured_output signature verified

async def arun(
    self,
    messages: list[BaseMessage],
    output_schema: Any = None,
) -> tuple[Any, list[StepLog]]:
    config = {"recursion_limit": self._definition.max_steps * 3}
    result = await self._graph.ainvoke(
        {"messages": list(messages), "steps": 0, "logs": []},
        config=config,
    )
    logs: list[StepLog] = result.get("logs", [])
    final_answer = self._extract_final_answer(result["messages"])

    # RUNTIME-04: structured output post-processing (D-15, D-16, D-17)
    if output_schema is not None:
        structured = self._llm.with_structured_output(output_schema).invoke(
            [HumanMessage(content=final_answer)]
        )
        return structured, logs   # D-18: return type changes to (Any, list[StepLog])

    return final_answer, logs    # unchanged when output_schema is None
```

**Note:** `with_structured_output().invoke()` is synchronous on `BaseChatModel`. If you need async, use `.ainvoke()` instead. For v1 the sync call is fine since it's a single post-processing step outside the graph.

### Pattern 5: AgentRuntime Wires Memory

**What:** `AgentRuntime.__init__` constructs the memory client and passes it to `build_graph()` (which passes it to `build_nodes()`).

```python
# eeagentforge/runtime/agent.py — __init__
from eeagentforge.memory.manager import get_memory  # lazy import

def __init__(self, definition, llm=None, registry=None) -> None:
    # ... existing llm/registry setup unchanged ...

    # Memory client (None for non-persistent strategies)
    self._memory = get_memory(definition)  # returns AsyncMemory | None

    self._graph = build_graph(
        llm=self._llm,
        tools=self._tools,
        definition=definition,
        memory=self._memory,    # new param
    )
```

`build_graph()` passes `memory` down to `build_nodes()`.

### Anti-Patterns to Avoid

- **Using `Memory` (sync) instead of `AsyncMemory`:** `Memory.add()` and `Memory.search()` are blocking — they will block the asyncio event loop inside `reason_node`. Always use `AsyncMemory` in async contexts.
- **Calling `memory.add()` outside the `reason_node` closure:** Storing memories in a separate LangGraph node requires adding a new state field and graph edge. The CONTEXT.md decision (D-05) keeps it inside `reason_node` as a closure call — no new graph nodes.
- **Passing raw LangChain `BaseMessage` objects to `memory.add()`:** mem0 expects `list[dict]` with `{"role": ..., "content": ...}` format. Convert before passing.
- **Using `yaml.load()` in new config code:** Always `yaml.safe_load()` (project-wide rule from CLAUDE.md).
- **Adding new `AgentState` fields for memory:** The state hard-cap is 12 fields; currently 3 are used. Memory is handled through closures, not state fields — per CONTEXT.md code_context note.
- **Raising exceptions from mem0 failures:** Log with `logger.warning()` and continue with no memories (D-discretion pattern). Never let a mem0 failure crash an agent turn.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Fact extraction from conversation | Custom regex / LLM prompt to extract facts | `memory.add(messages, agent_id=...)` with `infer=True` (default) | mem0 runs its own extraction LLM call internally — handles dedup, update, and delete of stale facts automatically |
| Semantic search over memories | Custom embedding + cosine similarity | `memory.search(query, agent_id=..., limit=k)` | mem0 handles embedding, vector storage, and re-ranking; returns ranked `{"results": [...]}` |
| Token budget enforcement | tiktoken counting / truncation loop | `limit=TOP_K` on `search()` | mem0's search already returns top-k by relevance; no counting needed |
| Agent memory isolation | Custom namespace prefix in collection names | `agent_id=definition.agent_id` param | mem0 enforces isolation at the storage level via metadata filters — not just collection naming |
| Structured output parsing | JSON.parse(llm_response) with regex fallback | `llm.with_structured_output(schema).invoke(text)` | `with_structured_output` uses provider-native structured output (Anthropic tool_use, OpenAI json_mode) — far more reliable than string parsing |

**Key insight:** mem0's `add()` with `infer=True` (the default) internally calls an LLM to decide whether to ADD, UPDATE, or DELETE related memories. This deduplication is non-trivial to hand-roll correctly and is handled automatically.

---

## Common Pitfalls

### Pitfall 1: mem0 Default Config Uses Qdrant Server (Not Local Path)

**What goes wrong:** `AsyncMemory()` (no args) uses the default `MemoryConfig`, which sets `path="/tmp/qdrant"` for qdrant but also sets `on_disk=False` — meaning vectors are in-memory only and lost on process restart.

**Why it happens:** The default `QdrantConfig` has `on_disk=False`. For v1 persistence, you need to explicitly set `on_disk=True`.

**How to avoid:** Always construct an explicit `MemoryConfig` with `on_disk=True` and a stable `path`. Use `collection_name=f"eeagentforge_{definition.agent_id}"` so each agent gets its own collection.

**Warning signs:** Memories work during a test run but are gone on the next run. Memory cross-test contamination in the test suite.

### Pitfall 2: ChromaDB Config Requires path OR host/port — Not Neither

**What goes wrong:** Attempting to use ChromaDB as the vector store without specifying `path` fails with a `ValueError` from `ChromaDbConfig.check_connection_config`.

**Why it happens:** `ChromaDbConfig` model validator enforces: either `path` (local) or `host`+`port` (server) or cloud credentials (`api_key`+`tenant`) must be present — no in-memory option.

**How to avoid:** Use qdrant for v1 (simpler config, already installed). If chromadb is needed later, install `chromadb>=1.5.5` and specify `path="/tmp/chroma"`.

### Pitfall 3: mem0 `add()` Expects `list[dict]` Not LangChain Messages

**What goes wrong:** Passing `list[BaseMessage]` directly to `memory.add(messages=...)` raises `Mem0ValidationError` (error_code: VALIDATION_003): "messages must be str, dict, or list[dict]".

**Why it happens:** mem0 accepts `str`, `dict`, or `list[{"role":..., "content":...}]`. LangChain `BaseMessage` objects are none of these.

**How to avoid:** Always convert before calling `memory.add()`:
```python
turn_messages = [
    {"role": "user",      "content": user_msg.content or ""},
    {"role": "assistant", "content": ai_response.content or ""},
]
await memory.add(messages=turn_messages, agent_id=agent_id)
```

### Pitfall 4: `memory.search()` Raises if No Isolation ID Provided

**What goes wrong:** Calling `memory.search(query="...")` without `user_id`, `agent_id`, or `run_id` raises `ValueError: "At least one of 'user_id', 'agent_id', or 'run_id' must be specified."` — confirmed in inspected source.

**Why it happens:** mem0 enforces that search results are always scoped — unscoped global search is not permitted.

**How to avoid:** Always pass `agent_id=definition.agent_id` (or guard with `if definition.agent_id` and skip search if agent_id is empty string).

**Warning signs:** Tests that create an `AgentDefinition` without an explicit `agent_id` will fail — the default is `""` which may trigger this. In tests, set `agent_id="test-agent"` in `make_definition()`.

### Pitfall 5: `AsyncMemory` Must Be Awaited — Not Just Called

**What goes wrong:** Treating `AsyncMemory` like sync `Memory` and forgetting `await` on `.search()` / `.add()` calls returns a coroutine object instead of a result.

**Why it happens:** `AsyncMemory.add` and `AsyncMemory.search` are `async def` — confirmed by `asyncio.iscoroutinefunction()` check during research.

**How to avoid:** Always `await memory.search(...)` and `await memory.add(...)` inside `async def reason_node`. Linters will catch this if `asyncio_mode = "auto"` is set in pytest.ini_options (already configured in pyproject.toml).

### Pitfall 6: `with_structured_output` is Sync on BaseChatModel

**What goes wrong:** Trying to `await llm.with_structured_output(schema).invoke(...)` fails with `TypeError: object str can't be used in 'await' expression`.

**Why it happens:** `BaseChatModel.with_structured_output()` returns a `Runnable`. `.invoke()` is synchronous. Use `.ainvoke()` if you need async.

**How to avoid:** For the post-ReAct structured output call in `arun()`, since it's a single sequential step (not inside an async LangGraph node), using sync `.invoke()` is fine. If you need async, use `await structured_llm.ainvoke(...)`.

### Pitfall 7: mem0 Needs an LLM for Fact Extraction — API Key Required at Runtime

**What goes wrong:** `AsyncMemory` construction succeeds but `memory.add()` fails at runtime with `LLMError` because no API key is set for the extraction LLM.

**Why it happens:** mem0 uses an LLM internally to extract structured facts from conversation turns (`infer=True` by default). This LLM needs a valid API key.

**How to avoid:** In tests, set `infer=False` when calling `memory.add()`, or mock `AsyncMemory.add` and `AsyncMemory.search` entirely (preferred for unit tests). In production, ensure the extraction LLM's API key env var is set.

**Testing solution:** Mock both methods:
```python
from unittest.mock import AsyncMock, patch
with patch("eeagentforge.memory.manager.AsyncMemory") as MockMem:
    mock_instance = AsyncMock()
    mock_instance.search.return_value = {"results": []}
    mock_instance.add.return_value = {"results": []}
    MockMem.return_value = mock_instance
```

---

## Code Examples

Verified from live inspection of mem0ai 1.0.10 installed in eeagentforge/.venv.

### mem0 AsyncMemory — Verified Signatures

```python
# Source: inspected mem0 1.0.10 at eeagentforge/.venv/lib/python3.11/site-packages/mem0/

# SEARCH — returns {"results": [{"id": "...", "memory": "...", "score": 0.8, ...}]}
result = await memory.search(
    query="user message text",      # str, required
    agent_id="my-agent-id",         # str, optional — use THIS for eeAgentForge
    limit=5,                         # int, default 100 — always set explicitly
)
memories = result.get("results", [])  # list[dict]
memory_texts = [m["memory"] for m in memories]  # m["memory"] is the extracted fact text

# ADD — returns {"results": [{"id": "...", "memory": "...", "event": "ADD"}]}
await memory.add(
    messages=[                                      # list[dict] with role/content
        {"role": "user",      "content": "I prefer Python over JavaScript"},
        {"role": "assistant", "content": "Noted! I'll keep that in mind."},
    ],
    agent_id="my-agent-id",                        # str — required, same key as search
    infer=True,                                     # bool default True — LLM extracts facts
)
```

### MemoryConfig Construction for Qdrant Local

```python
# Source: inspected MemoryConfig, VectorStoreConfig, QdrantConfig in mem0 1.0.10
from mem0 import AsyncMemory
from mem0.configs.base import MemoryConfig, VectorStoreConfig, LlmConfig, EmbedderConfig

config = MemoryConfig(
    vector_store=VectorStoreConfig(
        provider="qdrant",
        config={
            "collection_name": "eeagentforge_my_agent",
            "path": "/tmp/qdrant",   # local file path
            "on_disk": True,         # persist across process restarts
        },
    ),
    llm=LlmConfig(
        provider="openai",           # or "anthropic"
        config={"model": "gpt-4o-mini"},
    ),
    embedder=EmbedderConfig(
        provider="openai",
        config={},                   # uses default text-embedding-3-small
    ),
)
memory = AsyncMemory(config)
```

### from_config Pattern (Alternative)

```python
# Source: inspected Memory.from_config source in mem0 1.0.10
# from_config accepts a plain dict and constructs MemoryConfig internally
memory = AsyncMemory.from_config({
    "vector_store": {
        "provider": "qdrant",
        "config": {"collection_name": "my_agent", "path": "/tmp/qdrant", "on_disk": True},
    },
    "llm": {"provider": "openai", "config": {"model": "gpt-4o-mini"}},
    "embedder": {"provider": "openai", "config": {}},
})
# NOTE: AsyncMemory.from_config is inherited from Memory — verify it works on AsyncMemory
# Prefer direct constructor: AsyncMemory(config) with explicit MemoryConfig object
```

### with_structured_output (RUNTIME-04)

```python
# Source: inspected BaseChatModel.with_structured_output signature in langchain-core
from pydantic import BaseModel

class TaskResult(BaseModel):
    summary: str
    action_items: list[str]
    confidence: float

# .invoke() is sync; .ainvoke() is async
structured = self._llm.with_structured_output(TaskResult).invoke(
    [HumanMessage(content=final_answer)]
)
# structured is a TaskResult instance when schema is a Pydantic model
```

### Mock Pattern for Tests

```python
# Standard mock pattern for memory tests — avoids real API calls
from unittest.mock import AsyncMock, patch, MagicMock

@pytest.fixture
def mock_memory():
    """AsyncMemory stub for unit tests."""
    m = AsyncMock()
    m.search.return_value = {"results": [
        {"id": "mem-1", "memory": "User prefers Python.", "score": 0.9},
    ]}
    m.add.return_value = {"results": [{"id": "mem-2", "event": "ADD"}]}
    return m

# Usage: patch get_memory to return the mock
with patch("eeagentforge.memory.manager.get_memory", return_value=mock_memory):
    ...

# Or inject directly into build_nodes:
reason_node, tool_node = build_nodes(
    llm=stub_llm, tools={}, definition=definition, memory=mock_memory
)
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `Memory` (sync only) | `AsyncMemory` now ships in mem0ai 1.0.x | mem0ai 1.0.x series | No need for `run_in_executor` wrapping; direct `await` in async nodes |
| `user_id` only for isolation | Both `user_id` AND `agent_id` (and `run_id`) supported | mem0ai 1.0.x | Can scope memories by agent (not just user) — maps cleanly to `AgentDefinition.agent_id` |
| `Memory.from_config(dict)` as the only init path | Direct constructor `Memory(MemoryConfig(...))` also works | mem0ai 1.0.x | Explicit constructor preferred — avoids dict validation issues |
| mem0 0.1.x breaking changes every minor | mem0ai 1.0.x stable API | 1.0.0 release | Safe to pin `>=1.0.9` |
| `ConversationBufferMemory` (LangChain legacy) | LangGraph checkpointing + mem0 | LangChain 0.3+ | `ConversationBufferMemory` deprecated; do NOT use (already in CLAUDE.md forbidden list) |

**Deprecated/outdated:**
- `ConversationBufferMemory`, `ConversationSummaryMemory`: LangChain legacy — forbidden per CLAUDE.md
- `AgentExecutor`: Legacy LangChain agent runner — forbidden per CLAUDE.md; LangGraph StateGraph is the replacement
- `llm.invoke()` with raw strings: Use `[HumanMessage(content=text)]` list — required by `with_structured_output`

---

## Runtime State Inventory

> This phase is NOT a rename/refactor phase. mem0 stores new memory data under `agent_id` keys — there are no pre-existing stored records to migrate.

| Category | Items Found | Action Required |
|----------|-------------|------------------|
| Stored data | None — fresh mem0 install, no existing collections | None |
| Live service config | None — qdrant runs in-process (local path mode), no external service | None |
| OS-registered state | None | None |
| Secrets/env vars | OPENAI_API_KEY required at runtime for mem0 extraction LLM; ANTHROPIC_API_KEY if anthropic extraction model used | Set in env before running persistent agents; tests mock this away |
| Build artifacts | mem0ai added to pyproject.toml dependencies — uv.lock updated | `uv sync` required after pyproject.toml change |

---

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| mem0ai | MEMORY-02, 03, 04, 05 | After `uv add mem0ai>=1.0.9` | 1.0.10 | None — must install |
| qdrant-client | mem0 vector store | Already in venv | 1.17.1 | chromadb (needs extra install + different config) |
| openai API key | mem0 fact extraction (infer=True) | Not checked — env var | — | Mock in tests; use `infer=False` for local testing |
| Python 3.11 | Runtime | Confirmed (pyproject.toml) | 3.11 | — |
| pytest-asyncio | Async tests | Already installed | configured `asyncio_mode=auto` | — |

**Missing dependencies with no fallback:**
- mem0ai must be added to pyproject.toml and installed via `uv sync`

**Missing dependencies with fallback:**
- An OpenAI or Anthropic API key is required for `memory.add()` with `infer=True` at runtime. Tests bypass this by mocking `AsyncMemory.search` and `AsyncMemory.add`.

---

## Validation Architecture

### Test Framework

| Property | Value |
|----------|-------|
| Framework | pytest 8.x with pytest-asyncio |
| Config file | `eeagentforge/pyproject.toml` — `[tool.pytest.ini_options]` section |
| Quick run command | `cd eeagentforge && uv run pytest tests/memory/ tests/runtime/test_structured_output.py -x -q` |
| Full suite command | `cd eeagentforge && uv run pytest tests/ -x -q` |

### Phase Requirements to Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| MEMORY-01 | Session history preserved within one `arun()` call | Already covered by Phase 3 tests | `uv run pytest tests/runtime/test_agent.py -x` | Already exists |
| MEMORY-02 | `persistent` agent recalls fact from prior session | Integration (mock mem0) | `uv run pytest tests/memory/test_memory_search.py -x` | Wave 0 gap |
| MEMORY-03 | Injected memories respect `top_k=5` limit | Unit | `uv run pytest tests/memory/test_memory_search.py::test_top_k_limit -x` | Wave 0 gap |
| MEMORY-04 | Two agents never see each other's memories | Unit (mock mem0) | `uv run pytest tests/memory/test_memory_isolation.py -x` | Wave 0 gap |
| MEMORY-05 | `none` strategy → zero mem0 calls | Unit (verify mock not called) | `uv run pytest tests/memory/test_memory_none.py -x` | Wave 0 gap |
| RUNTIME-04 | `output_schema` produces structured result | Unit | `uv run pytest tests/runtime/test_structured_output.py -x` | Wave 0 gap |

### Sampling Rate

- **Per task commit:** `cd eeagentforge && uv run pytest tests/memory/ tests/runtime/ -x -q`
- **Per wave merge:** `cd eeagentforge && uv run pytest tests/ -x -q`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps (must create before implementation)

- [ ] `eeagentforge/memory/__init__.py` — module init
- [ ] `eeagentforge/memory/manager.py` — `get_memory()` factory (Wave 0 skeleton)
- [ ] `tests/memory/__init__.py` — test package init
- [ ] `tests/memory/conftest.py` — `mock_memory` fixture, `make_persistent_definition()` helper
- [ ] `tests/memory/test_memory_search.py` — covers MEMORY-02, MEMORY-03
- [ ] `tests/memory/test_memory_isolation.py` — covers MEMORY-04
- [ ] `tests/memory/test_memory_none.py` — covers MEMORY-05
- [ ] `tests/runtime/test_structured_output.py` — covers RUNTIME-04

---

## Open Questions

1. **`from_config` on AsyncMemory**
   - What we know: `AsyncMemory` inherits from `MemoryBase`, not from `Memory`. `Memory.from_config` is defined on `Memory`. Whether `AsyncMemory` also has `from_config` inherited was not verified.
   - What's unclear: Does `AsyncMemory.from_config(dict)` work, or only the direct constructor `AsyncMemory(MemoryConfig(...))`?
   - Recommendation: Use the direct constructor pattern `AsyncMemory(config)` — it is confirmed to work and is more explicit. Avoid `from_config` on `AsyncMemory` until verified.

2. **mem0 extraction LLM in tests**
   - What we know: `memory.add()` with `infer=True` (default) calls an external LLM. Tests cannot do this without real API keys.
   - What's unclear: Whether `infer=False` can be used for integration tests that want to verify storage without extraction.
   - Recommendation: All unit tests mock `AsyncMemory` entirely. If an integration test is written that tests actual storage, use `infer=False` and a local Ollama model, or mark it with `@pytest.mark.skip` unless a real key is available.

3. **Empty `agent_id` guard**
   - What we know: `AgentDefinition.agent_id` defaults to `""`. `memory.search(agent_id="")` behavior was not tested — it may raise or return unscoped results.
   - What's unclear: Whether mem0 treats empty string `agent_id` as "no filter" (dangerous) or "no match" (safe).
   - Recommendation: In `get_memory()`, raise a `ValueError` early if `definition.agent_id == ""` and strategy is `"persistent"`. Document this as a requirement: persistent agents must have a non-empty `agent_id`.

---

## Project Constraints (from CLAUDE.md)

The following directives from `CLAUDE.md` and project rules apply to Phase 4:

| Directive | Source | Impact on Phase 4 |
|-----------|--------|-------------------|
| `yaml.safe_load()` always — never `yaml.load()` | CLAUDE.md security | No YAML parsing in memory module; already enforced in config layer |
| No hardcoded secrets — use env vars | security.md | mem0 extraction LLM API keys read from env vars; never in config files |
| Pydantic v2 `BaseModel` with `ConfigDict(extra='forbid')` | Phase 1 established pattern | Any new config models in memory module must follow this pattern |
| Async-first — all LLM calls use `await` | Phase 3 established pattern | Use `AsyncMemory` + `await memory.search()` / `await memory.add()` |
| Mock/stub approach in CI — no real API calls | Phase 2/3 established pattern | `AsyncMemory.search` and `AsyncMemory.add` must be patchable in tests |
| `get_llm(definition)` lazy-import factory pattern | Phase 2 established pattern | `get_memory(definition)` follows same lazy-import + factory pattern |
| `AgentState` hard cap at 12 fields | Phase 3 established pattern | Memory adds NO new `AgentState` fields — closures only |
| `ConfigDict(extra="forbid")` on all Pydantic models | Phase 1 established pattern | `MemoryConfig` already has this; no changes needed |
| TDD: write failing test first | CLAUDE.md | Wave 0 creates RED test files before implementation |
| Functions < 50 lines, files < 800 lines | coding-style.md | `manager.py` and modified `nodes.py` must stay within limits |

---

## Sources

### Primary (HIGH confidence)

- mem0ai 1.0.10 installed package — live inspection via `uv run python -c "import inspect; import mem0; ..."` in eeagentforge/.venv
  - `AsyncMemory.__init__`, `AsyncMemory.add`, `AsyncMemory.search` signatures
  - `MemoryConfig`, `VectorStoreConfig`, `LlmConfig`, `EmbedderConfig` field structures
  - `QdrantConfig` field structures (including `on_disk`, `path` defaults)
  - `ChromaDbConfig` validator behavior (requires path or host/port — no in-memory option)
  - Exception hierarchy in `mem0.exceptions`
- qdrant-client 1.17.1 — confirmed installed in eeagentforge/.venv via `importlib.metadata`
- langchain-core `BaseChatModel.with_structured_output` signature — live inspection in installed package
- `pyproject.toml` — existing dependencies and pytest config
- `eeagentforge/runtime/nodes.py`, `agent.py`, `state.py`, `graph.py` — actual source files read
- `eeagentforge/config/models.py` — `AgentDefinition.memory` (MemoryConfig) and `agent_id` field confirmed
- `.planning/phases/04-memory-integration/04-CONTEXT.md` — locked decisions D-01 through D-18

### Secondary (MEDIUM confidence)

- PyPI JSON API (`https://pypi.org/pypi/mem0ai/json`) — version 1.0.10 confirmed as current stable
- PyPI JSON API (`https://pypi.org/pypi/chromadb/json`) — version 1.5.5 confirmed

### Tertiary (LOW confidence — not needed, decisions already locked)

- Architecture patterns for async memory injection in LangGraph — training data (consistent with live inspection findings)

---

## Metadata

**Confidence breakdown:**

- Standard stack: HIGH — all versions verified against installed packages and PyPI JSON API
- Architecture: HIGH — integration points read from actual source files; mem0 API signatures live-inspected
- Pitfalls: HIGH — discovered from live code inspection (ChromaDbConfig validator, search() ValueError, sync vs async distinction)
- mem0 `from_config` on AsyncMemory: MEDIUM — direct constructor confirmed; `from_config` on AsyncMemory not tested

**Research date:** 2026-04-02
**Valid until:** 2026-05-02 (mem0 1.0.x is stable; re-verify if upgrading beyond 1.0.x)

---

## RESEARCH COMPLETE

**Phase:** 04 - memory-integration
**Confidence:** HIGH

### Key Findings

- mem0 1.0.10 has `AsyncMemory` with native `async def add()` and `async def search()` — no `run_in_executor` wrapper needed
- The isolation parameter is `agent_id` (not `user_id`) — confirmed from live signature inspection. Both are supported; use `agent_id=definition.agent_id`.
- `memory.search()` raises `ValueError` if no isolation ID is provided — always pass `agent_id`
- `memory.add()` expects `list[dict]` with `{"role", "content"}` keys — NOT LangChain `BaseMessage` objects
- ChromaDB cannot be used in pure in-memory mode (its config validator requires `path` or `host/port`) — use qdrant which is already installed
- `BaseChatModel.with_structured_output(schema).invoke(messages)` is the correct RUNTIME-04 pattern — confirmed from LangChain source
- `AgentState` unchanged — memory via closures, zero new state fields

### File Created

`.planning/phases/04-memory-integration/04-RESEARCH.md`

### Confidence Assessment

| Area | Level | Reason |
|------|-------|--------|
| Standard Stack | HIGH | Live inspection of installed mem0ai 1.0.10 + qdrant-client 1.17.1 in project venv |
| mem0 API Signatures | HIGH | `inspect.signature()` run against installed package — not training data |
| Architecture | HIGH | Integration points read from actual nodes.py, agent.py, graph.py source |
| Pitfalls | HIGH | ChromaDb validator, search() ValueError, sync/async distinction — all verified from source |
| from_config on AsyncMemory | MEDIUM | Direct constructor confirmed; from_config on AsyncMemory subclass not tested |

### Open Questions

1. Whether `AsyncMemory.from_config()` works (recommend using direct constructor to avoid ambiguity)
2. How mem0 treats `agent_id=""` — recommend raising ValueError early in `get_memory()` if agent_id is empty string and strategy is persistent
3. Integration tests with real mem0 storage require an LLM API key — all unit tests should mock AsyncMemory entirely

### Ready for Planning

Research complete. Planner can now create PLAN.md files covering:
- Wave 0: Test skeletons (RED) for MEMORY-02/03/04/05 and RUNTIME-04
- Wave 1: `eeagentforge/memory/manager.py` + `get_memory()` factory
- Wave 2: `nodes.py` modification (memory injection in `reason_node`)
- Wave 3: `agent.py` modification (RUNTIME-04 post-ReAct structured output)
- Wave 4: pyproject.toml dependency update + full suite green
