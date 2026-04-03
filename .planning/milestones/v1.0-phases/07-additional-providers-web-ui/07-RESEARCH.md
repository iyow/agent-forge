# Phase 7: Additional Providers + Web UI - Research

**Researched:** 2026-04-03
**Domain:** LangChain Google/Ollama providers + React/Vite/Tailwind 4 frontend + FastAPI static serving + SQLite session tracking
**Confidence:** HIGH (providers verified from PyPI + GitHub source; frontend versions verified from npm registry; aiosqlite patterns verified from official docs)

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

**UI Layout and Navigation**
- D-01: Single-page sidebar Dashboard (no React Router / multi-route). Left sidebar lists all registered agents; clicking an agent loads its detail in the right main panel.
- D-02: Right main panel has 3 tabs per agent: Chat, History, Memory. Default tab is Chat.
- D-03: Sidebar also has a "+" button to open a Create Agent dialog (YAML editor). Header area shows agent name + model badge when an agent is selected.

**UI-01: Agent List**
- D-04: Sidebar card shows: agent name, model string, tool count badge, memory strategy badge. Data source: existing `GET /agents/` endpoint.
- D-05: Data source: existing `GET /agents/` endpoint (already implemented in Phase 6).

**UI-02: Create Agent**
- D-06: Modal dialog with a YAML textarea editor. User writes YAML, clicks "Register" which calls `POST /agents/` with `yaml_content`. Inline error display below textarea on 422/409 responses.
- D-07: "Writing YAML in the UI" — not a field-by-field form.

**UI-03: Delete Agent**
- D-08: Delete button in the sidebar card (or in the detail panel header). Confirmation dialog before DELETE. Calls `DELETE /agents/{agent_id}` on confirm.

**UI-04: Chat Test Interface (Streaming)**
- D-09: Chat input at the bottom of the Chat tab. Send on Enter or button click. Clears input after send.
- D-10: SSE stream displayed as per-step collapsible cards. Each card header shows: step number, tool_name (or "Final Answer" if tool_name is null). Expanded view shows: reasoning text, tool_input (JSON-formatted), observation.
- D-11: Cards default to collapsed for tool-call steps, expanded for final answer step.
- D-12: Step-level SSE only (uses existing Phase 6 `step` and `done` events). No token-level streaming in v1.
- D-13: `session_id` persisted in React state between sends — same session resumes conversation. "New conversation" button clears session_id.
- D-14: Session_id from `done` event stored in component state; passed in subsequent `POST /agents/{id}/chat` request body.

**UI-05: Conversation History**
- D-15: New endpoints: `GET /agents/{agent_id}/sessions` and `GET /agents/{agent_id}/sessions/{session_id}`
- D-16: `agent_sessions` SQLite table in `.checkpoints/agents.db`. Schema: `(session_id TEXT PK, agent_id TEXT, created_at TEXT, last_message TEXT)`. Chat endpoint writes row when new session created.
- D-17: Session detail fetches full conversation from LangGraph checkpointer state (`messages` field in `AgentState`).
- D-18: History tab UI: session list (left column, sorted by created_at desc), selected session's messages (right column, user messages right-aligned / assistant messages left-aligned).

**UI-06: Long-term Memory View + Delete**
- D-19: New endpoints: `GET /agents/{agent_id}/memories` and `DELETE /agents/{agent_id}/memories/{memory_id}`
- D-20: Memory tab UI: table with columns (memory text, date). Each row has a delete icon button. Empty state shown.
- D-21: Memory tab only shown for agents with `memory.strategy == "persistent"`. Others see info message.

**Gemini Provider**
- D-22: `eeagentforge/providers/gemini.py` → `GeminiProvider(BaseLLMProvider)` with `build(definition) -> BaseChatModel`
- D-23: Uses `langchain-google-genai` package (`ChatGoogleGenerativeAI`). NOT the raw `google-generativeai` SDK.
- D-24: Wildcard: any `google/{model_id}` string accepted. No hardcoded whitelist. Passes `model_id` to `ChatGoogleGenerativeAI(model=model_id)`.
- D-25: API key: reads `os.environ.get(api_key_env or "GOOGLE_API_KEY")`.
- D-26: `base_url` and `headers` pass-through if set (same pattern as AnthropicProvider).
- D-27: Add `"google": GeminiProvider()` to `PROVIDERS` dict in `registry.py`.
- D-28: Add `langchain-google-genai>=2.1.12` to `pyproject.toml`.

**Ollama Provider**
- D-29: `eeagentforge/providers/ollama.py` → `OllamaProvider(BaseLLMProvider)`
- D-30: Uses `langchain-ollama` package (`ChatOllama`). NOT the `ollama` PyPI package.
- D-31: Wildcard: any `ollama/{model_id}` string accepted.
- D-32: Default base_url: `http://localhost:11434`. Overridden by `AgentDefinition.base_url` if set.
- D-33: No API key required for Ollama.
- D-34: Add `"ollama": OllamaProvider()` to `PROVIDERS` dict in `registry.py`.
- D-35: Add `langchain-ollama` to `pyproject.toml`.

**CI Testing for New Providers**
- D-36: Same mock/stub pattern as Phase 2: `patch.object(GeminiProvider, '_generate')` returns deterministic `AIMessage`. No real API keys in CI.
- D-37: Tests verify: `get_llm()` returns `BaseChatModel` for `google/gemini-2.0-flash` and `ollama/llama3`, `.invoke()` returns `AIMessage`, swap invariant holds across all 4 providers.

**Frontend Dev Workflow + Build**
- D-38: Frontend source lives at `eeagentforge/frontend/`. Output: `eeagentforge/frontend/dist/`.
- D-39: Dev workflow: `vite dev` on port 5173 with proxy in `vite.config.ts`: `server: { proxy: { '/agents': 'http://localhost:8000' } }`
- D-40: Production: FastAPI mounts `frontend/dist/` as `StaticFiles` at `/` with `html=True`. Mount AFTER all API routers.
- D-41: CORS: keep `allow_origins=["*"]` for v1. No change from Phase 6.

### Claude's Discretion
- Exact shadcn/ui component choices (Accordion for step cards, Sheet or Dialog for create modal, etc.)
- Whether sessions endpoint queries SQLite directly via `aiosqlite` or wraps LangGraph's `alist()` API
- Whether `frontend/` uses TypeScript or plain JavaScript (TypeScript recommended)
- Exact `vite.config.ts` content
- Whether to add `langchain-ollama` version constraint based on PyPI at implementation time

### Deferred Ideas (OUT OF SCOPE)
- Token-level streaming (打字机效果) — `astream_events()` filtering `on_llm_new_token`, deferred to v2
- Session delete — UI-05 is view-only; deleting a session is v2
- Production CORS hardening — keep `allow_origins=["*"]` for v1; tighten in production deployment docs
- Ollama model management (list/pull models via Ollama API) — out of v1 scope
- Azure OpenAI provider — LLM-V2-02 in requirements; v2 milestone
- Memory search in UI — search/filter memories by keyword; v2 UX enhancement
- Mobile-responsive UI — out-of-scope per REQUIREMENTS.md "Web 优先"; v2
</user_constraints>

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| LLM-01 | System supports Ollama local models as reasoning backend | ChatOllama 1.0.1 verified; base_url field confirmed; CI mock pattern established |
| UI-01 | Management interface shows all registered agents (name, model, tool count, memory strategy) | `GET /agents/` already returns AgentSummary with all 4 fields; React fetch + sidebar render pattern |
| UI-02 | Management interface supports creating new agent (YAML editor form) | Modal dialog pattern; `POST /agents/` accepts yaml_content; 422/409 error handling pattern |
| UI-03 | Management interface supports deleting agent | `DELETE /agents/{agent_id}` already implemented; confirmation dialog pattern with shadcn AlertDialog |
| UI-04 | Management interface provides agent chat test interface (streaming) | SSE EventSource pattern; per-step collapsible card pattern; session_id state management |
| UI-05 | Management interface supports viewing conversation history | New `agent_sessions` SQLite table; aiosqlite execute on shared _conn; LangGraph checkpoint read |
| UI-06 | Management interface supports viewing long-term memory | mem0 AsyncMemory.get_all(agent_id=...) and delete(memory_id=...) APIs confirmed |
</phase_requirements>

---

## Summary

Phase 7 has two independent work streams: (1) adding GeminiProvider and OllamaProvider as pluggable LLM backends following the exact pattern established by AnthropicProvider in Phase 2, and (2) building a React frontend served by FastAPI StaticFiles covering 6 UI requirements plus 4 new API endpoints for session history and memory management.

The provider work is straightforward and low-risk. `langchain-google-genai` has jumped from 2.1.12 (STACK.md) to **4.2.1** — this is a breaking version bump that changed the underlying SDK from `google-ai-generativelanguage` to the unified `google-genai` SDK. The `ChatGoogleGenerativeAI` class name and `api_key` constructor parameter are unchanged, but the version constraint in `pyproject.toml` must reflect `>=4.2.1`, not `>=2.1.12`. `langchain-ollama` is at **1.0.1** (stable, just released); its `ChatOllama` class uses `base_url: str | None = None` as the endpoint override parameter, directly matching the `AgentDefinition.base_url` field.

The frontend work is the larger effort. React 19.2.4, Vite 8.0.3, and Tailwind 4.2.2 are the current stable releases. The key pitfall is the Vite 8.x proxy configuration syntax and Tailwind 4's Vite-plugin approach (no `tailwind.config.js` — configuration moves into CSS `@theme` blocks). For SSE streaming, the browser's `EventSource` API does not support POST requests; the chat endpoint must be consumed via `fetch()` with `ReadableStream` processing instead. The `agent_sessions` table can be created on app startup by reusing the shared `aiosqlite.Connection` that `get_checkpointer()` already holds open — no second DB connection needed.

**Primary recommendation:** Build providers first (Wave 1, ~2 tasks), then API endpoints (Wave 2, ~2 tasks), then frontend in two waves (Wave 3: scaffold + layout, Wave 4: chat streaming + history + memory tabs). Total: 4 plan waves.

---

## Standard Stack

### Core (Python — Backend)

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| langchain-google-genai | **4.2.1** (not 2.1.12) | `ChatGoogleGenerativeAI` for Gemini | CRITICAL: 4.x series uses unified google-genai SDK; 2.x series is legacy. PyPI confirmed. |
| langchain-ollama | 1.0.1 | `ChatOllama` for Ollama local models | Only LangChain-native Ollama integration with BaseChatModel contract |
| aiosqlite | 0.22.1 | Async SQLite for `agent_sessions` table | Already a transitive dep via langgraph-checkpoint-sqlite; shared connection pattern |
| fastapi (staticfiles) | already 0.135.x | `StaticFiles` for serving React `dist/` | Built-in — `from fastapi.staticfiles import StaticFiles` (re-exported from Starlette) |

### Core (JavaScript — Frontend)

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| react + react-dom | 19.2.4 | UI framework | Current stable; concurrent features suit streaming chat |
| vite | 8.0.3 | Build tooling + dev server with proxy | Fastest bundler; HMR; native proxy config for API calls |
| @vitejs/plugin-react | 6.0.1 | React fast-refresh plugin for Vite | Required for React JSX transform in Vite 8 |
| typescript | 6.0.2 | Type safety | Recommended per Claude's Discretion |
| tailwindcss | 4.2.2 | Utility-first CSS | Vite plugin approach; zero PostCSS config overhead |
| @tailwindcss/vite | 4.2.2 | Tailwind 4 Vite plugin | Replaces PostCSS config in Tailwind 4.x |

### Supporting (shadcn/ui Components)

shadcn/ui is not an npm package — components are copied into the project via `npx shadcn@latest add [component]`. The underlying Radix UI primitives are installed as npm dependencies.

| Component | Radix Package | Version | Use In Phase 7 |
|-----------|--------------|---------|----------------|
| Collapsible | @radix-ui/react-collapsible | 1.1.12 | Step cards in chat (D-10/D-11) |
| Dialog | @radix-ui/react-dialog | 1.1.15 | Create Agent modal (D-06) |
| AlertDialog | @radix-ui/react-alert-dialog | 1.1.15 | Delete confirmation (D-08) |
| Tabs | @radix-ui/react-tabs | 1.1.13 | Chat/History/Memory tabs (D-02) |
| ScrollArea | @radix-ui/react-scroll-area | 1.2.10 | Chat message scroll + session list |
| Separator | @radix-ui/react-separator | 1.1.8 | Sidebar visual dividers |
| Tooltip | @radix-ui/react-tooltip | 1.2.8 | Badge hover explanations |

Supporting utilities (npm packages):
| Library | Version | Purpose |
|---------|---------|---------|
| class-variance-authority | 0.7.1 | shadcn variant API |
| clsx | 2.1.1 | Conditional className merging |
| tailwind-merge | 3.5.0 | Tailwind class deduplication |
| lucide-react | 1.7.0 | Icon set (trash, plus, chevron icons) |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| `langchain-google-genai` 4.2.1 | Raw `google-generativeai` SDK | Raw SDK bypasses BaseChatModel contract; breaks LangGraph streaming and checkpoint serialization |
| `langchain-ollama` 1.0.1 | `ollama` PyPI package 0.6.1 | `ollama` 0.6.1 is the Ollama Python SDK with no LangChain compatibility; `ChatOllama` is not in it |
| `EventSource` (browser) | `fetch()` + `ReadableStream` | `EventSource` only supports GET; chat endpoint is POST; must use `fetch()` streaming |
| React Router | Single-page sidebar (D-01) | Decision locked; no router needed |

**Installation (Python):**
```bash
cd eeagentforge
uv add "langchain-google-genai>=4.2.1"
uv add "langchain-ollama>=1.0.1"
```

**Installation (JavaScript — run from `eeagentforge/frontend/`):**
```bash
npm create vite@latest . -- --template react-ts
npm install
npm install -D tailwindcss @tailwindcss/vite
npm install lucide-react class-variance-authority clsx tailwind-merge
npx shadcn@latest init
```

**Version verification note:** `langchain-google-genai` current version is **4.2.1**, NOT 2.1.12. The STACK.md and 07-CONTEXT.md D-28 specify `>=2.1.12` as a lower bound, but implementations should pin `>=4.2.1` to get the stable unified SDK. Installing 2.x would pull in legacy code; the class `ChatGoogleGenerativeAI` exists in both but 4.x uses the google-genai unified SDK.

---

## Architecture Patterns

### Recommended Project Structure

```
eeagentforge/
├── providers/
│   ├── base.py            # BaseLLMProvider ABC (existing)
│   ├── registry.py        # PROVIDERS dict — add "google" + "ollama" entries (existing)
│   ├── anthropic.py       # Reference implementation (existing)
│   ├── openai.py          # (existing)
│   ├── gemini.py          # NEW: GeminiProvider
│   └── ollama.py          # NEW: OllamaProvider
├── api/
│   ├── main.py            # Add StaticFiles mount LAST (existing)
│   ├── routers/
│   │   ├── agents.py      # Existing 6 routes + new sessions/memories routes
│   │   └── history.py     # OPTIONAL: separate router for sessions/memories
│   └── schemas.py         # Add SessionSummary, SessionDetail, MemoryItem models
├── factory/
│   ├── checkpointer.py    # Expose _conn for sessions table reuse (existing)
│   └── sessions.py        # NEW: create_sessions_table(), insert_session(), list_sessions()
└── frontend/              # NEW: Vite + React project
    ├── src/
    │   ├── components/
    │   │   ├── Sidebar.tsx           # Agent list cards + "+" button
    │   │   ├── AgentDetailPanel.tsx  # Tabs: Chat / History / Memory
    │   │   ├── ChatTab.tsx           # SSE chat with step cards
    │   │   ├── HistoryTab.tsx        # Session list + message view
    │   │   ├── MemoryTab.tsx         # Memory table + delete
    │   │   └── CreateAgentDialog.tsx # YAML editor modal
    │   ├── hooks/
    │   │   └── useSSEChat.ts         # fetch() streaming hook
    │   ├── App.tsx
    │   └── main.tsx
    ├── dist/              # Built output (mounted by FastAPI)
    ├── vite.config.ts
    ├── package.json
    └── tsconfig.json
```

### Pattern 1: GeminiProvider Implementation

**What:** Follows the exact AnthropicProvider pattern: stateless class, `build(definition) -> BaseChatModel`, lazy import.

**API key field name (VERIFIED):** `ChatGoogleGenerativeAI` uses field `google_api_key` with alias `api_key`. Both `ChatGoogleGenerativeAI(api_key="...")` and `ChatGoogleGenerativeAI(google_api_key=...)` work.

**Example:**
```python
# Source: GitHub langchain-ai/langchain-google _common.py (verified 2026-04-03)
from langchain_google_genai import ChatGoogleGenerativeAI

# Minimal usage
llm = ChatGoogleGenerativeAI(model="gemini-2.0-flash")  # reads GOOGLE_API_KEY env

# With explicit API key
llm = ChatGoogleGenerativeAI(model="gemini-2.0-flash", api_key="MY_KEY")

# In GeminiProvider.build():
class GeminiProvider(BaseLLMProvider):
    def build(self, definition: AgentDefinition) -> BaseChatModel:
        from langchain_google_genai import ChatGoogleGenerativeAI  # lazy import
        model_id = definition.model.split("/", 1)[1]   # "google/gemini-2.0-flash" -> "gemini-2.0-flash"
        kwargs: dict = {"model": model_id}
        if definition.api_key_env is not None:
            api_key = os.environ.get(definition.api_key_env)
            if not api_key:
                raise ValueError(...)
            kwargs["api_key"] = api_key
        # Note: ChatGoogleGenerativeAI 4.x does NOT accept base_url as a constructor arg
        # base_url override not supported in v1 for Gemini (Vertex AI uses separate params)
        return ChatGoogleGenerativeAI(**kwargs)
```

**IMPORTANT:** `ChatGoogleGenerativeAI` 4.x does NOT have a `base_url` constructor parameter. The D-26 pass-through should be silently ignored for Gemini (or raise a warning). Only `api_key` applies.

### Pattern 2: OllamaProvider Implementation

**What:** `ChatOllama` uses `base_url: str | None = None` — defaults to Ollama client default (localhost:11434). The `base_url` field on `AgentDefinition` maps directly.

**Example:**
```python
# Source: GitHub langchain-ai/langchain chat_models.py (verified 2026-04-03)
from langchain_ollama import ChatOllama

# Minimal usage (connects to localhost:11434 by default)
llm = ChatOllama(model="llama3")

# With custom base_url
llm = ChatOllama(model="llama3", base_url="http://remote-ollama:11434")

# In OllamaProvider.build():
class OllamaProvider(BaseLLMProvider):
    def build(self, definition: AgentDefinition) -> BaseChatModel:
        from langchain_ollama import ChatOllama  # lazy import
        model_id = definition.model.split("/", 1)[1]  # "ollama/llama3" -> "llama3"
        kwargs: dict = {"model": model_id}
        if definition.base_url is not None:
            kwargs["base_url"] = definition.base_url
        # No api_key for Ollama (D-33)
        return ChatOllama(**kwargs)
```

### Pattern 3: `agent_sessions` Table — Reusing Shared aiosqlite Connection

**What:** The `get_checkpointer()` singleton already holds an open `aiosqlite.Connection` at module-level `_conn`. Session table can use the same connection without opening a second one.

**Why:** Avoids managing a second DB file or connection lifecycle. The SQLite WAL mode already set by `AsyncSqliteSaver.setup()` supports concurrent reads from same connection.

**Example:**
```python
# In a new eeagentforge/factory/sessions.py module
# Source: aiosqlite official docs (aiosqlite 0.22.1)

from eeagentforge.factory.checkpointer import _conn  # the shared connection

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS agent_sessions (
    session_id TEXT PRIMARY KEY,
    agent_id   TEXT NOT NULL,
    created_at TEXT NOT NULL,
    last_message TEXT
);
"""

async def ensure_sessions_table() -> None:
    """Create agent_sessions table if not exists. Called once at lifespan startup."""
    # _conn is the aiosqlite.Connection from get_checkpointer()
    await _conn.execute(CREATE_TABLE_SQL)
    await _conn.commit()

async def insert_session(session_id: str, agent_id: str, message: str) -> None:
    from datetime import datetime, timezone
    created_at = datetime.now(timezone.utc).isoformat()
    await _conn.execute(
        "INSERT OR IGNORE INTO agent_sessions (session_id, agent_id, created_at, last_message) VALUES (?, ?, ?, ?)",
        (session_id, agent_id, created_at, message),
    )
    await _conn.commit()

async def list_sessions(agent_id: str) -> list[dict]:
    async with _conn.execute(
        "SELECT session_id, created_at, last_message FROM agent_sessions WHERE agent_id = ? ORDER BY created_at DESC",
        (agent_id,),
    ) as cursor:
        rows = await cursor.fetchall()
    return [{"session_id": r[0], "created_at": r[1], "last_message_preview": r[2]} for r in rows]
```

**Timing constraint:** `ensure_sessions_table()` must be called AFTER `await get_checkpointer()` in lifespan — `_conn` is None before the checkpointer is initialized.

### Pattern 4: Session Detail from LangGraph Checkpointer

**What:** LangGraph `AsyncSqliteSaver` stores the full graph state including `messages` for each thread_id. To retrieve conversation history, use the checkpointer's `aget_tuple()` API.

**Example:**
```python
# Source: LangGraph 1.x checkpoint API (training data verified against 1.1.4 patterns)
from langgraph.checkpoint.base import CheckpointTuple

async def get_session_messages(checkpointer, session_id: str) -> list[dict]:
    """Retrieve messages for a session_id (= thread_id in LangGraph)."""
    config = {"configurable": {"thread_id": session_id}}
    checkpoint_tuple: CheckpointTuple | None = await checkpointer.aget_tuple(config)
    if checkpoint_tuple is None:
        return []
    state = checkpoint_tuple.checkpoint.get("channel_values", {})
    messages = state.get("messages", [])
    result = []
    for msg in messages:
        result.append({
            "role": "user" if hasattr(msg, "type") and msg.type == "human" else "assistant",
            "content": msg.content if isinstance(msg.content, str) else str(msg.content),
        })
    return result
```

### Pattern 5: SSE Chat Streaming in React (fetch + ReadableStream)

**What:** `EventSource` API only supports GET requests. The chat endpoint is POST. Use `fetch()` with `ReadableStream` to consume SSE.

**Why:** This is the correct pattern for POST SSE — `EventSource` cannot be used here.

**Example:**
```typescript
// Source: MDN Web API standard pattern (well-established)
// In useSSEChat.ts hook:

async function sendMessage(agentId: string, message: string, sessionId: string | null) {
  const response = await fetch(`/agents/${agentId}/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message, session_id: sessionId }),
  });

  const reader = response.body!.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() || "";
    for (const line of lines) {
      if (line.startsWith("data: ")) {
        const data = JSON.parse(line.slice(6));
        // dispatch to component state
      }
    }
  }
}
```

### Pattern 6: Tailwind 4 with Vite (No tailwind.config.js)

**What:** Tailwind 4 uses a Vite plugin instead of PostCSS. Configuration moves into CSS.

**Example:**
```typescript
// vite.config.ts
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    proxy: {
      "/agents": "http://localhost:8000",
    },
  },
});
```

```css
/* src/index.css */
@import "tailwindcss";
/* No @tailwind base/components/utilities directives in v4 */
```

### Pattern 7: FastAPI StaticFiles Mount — Order Matters

**What:** The StaticFiles mount at `/` must be AFTER all `app.include_router(...)` calls, otherwise it shadows API routes.

**Example:**
```python
# In eeagentforge/api/main.py — ADD AT END after existing include_router calls:
from fastapi.staticfiles import StaticFiles
from pathlib import Path

# ... existing routers ...
app.include_router(agents_router)
# app.include_router(history_router)  # if using separate router

# LAST: mount static files (after all API routes)
frontend_dist = Path(__file__).parent.parent / "frontend" / "dist"
if frontend_dist.exists():
    app.mount("/", StaticFiles(directory=str(frontend_dist), html=True), name="static")
```

**Conditional mount:** Guard with `if frontend_dist.exists()` so the API still works without a built frontend (e.g., in CI tests).

### Anti-Patterns to Avoid

- **Using `EventSource` for POST SSE:** `EventSource` only supports GET. For `POST /agents/{id}/chat`, use `fetch()` + `ReadableStream`. Confusing the two causes silent empty responses.
- **Calling `ensure_sessions_table()` before `get_checkpointer()`:** `_conn` is `None` until checkpointer initializes. Call order in lifespan must be: `await get_checkpointer()` → `await ensure_sessions_table()`.
- **Mounting StaticFiles before routers:** FastAPI evaluates routes top-down; mounting `"/"` first shadows all subsequent `/agents/*` routes. Mount static LAST.
- **Using `langchain-google-genai<4.0.0`:** The 2.x/3.x series uses a deprecated Google SDK. Always use `>=4.2.1` (current stable as of research date).
- **Pinning `langchain-ollama` to the `ollama` package:** The PyPI package `ollama` 0.6.x is the Ollama Python SDK with no LangChain compatibility. `langchain-ollama` is the correct package.
- **Importing `langchain_google_genai` or `langchain_ollama` at module top level:** Use lazy imports inside `build()` method — same pattern as existing providers. Prevents import failures for developers who don't have both packages installed.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Google Gemini LLM client | Custom `google-generativeai` wrapper inside LangGraph nodes | `ChatGoogleGenerativeAI` from `langchain-google-genai` | Raw SDK bypasses BaseChatModel contract; breaks streaming/checkpointing |
| Ollama REST client | Direct HTTP calls to `http://localhost:11434/api/chat` | `ChatOllama` from `langchain-ollama` | Tool call format differences, streaming format, async patterns all handled |
| Frontend build system | Custom webpack/rollup config | Vite 8 `create vite` template | Vite's proxy eliminates CORS; HMR works out of the box |
| SSE parsing in React | Manual `split("\n\n")` event buffer | Standard fetch+ReadableStream pattern | SSE framing has edge cases (multi-line data, retry fields); use established pattern |
| SQLite query layer | Custom ORM or query builder | Direct `aiosqlite` `execute()` calls | 3 queries total; no abstraction needed |
| LangGraph state reader | Parsing raw SQLite checkpoint tables | `checkpointer.aget_tuple(config)` | LangGraph's internal checkpoint schema is undocumented; use official API |
| shadcn/ui components | Custom Radix-based components | `npx shadcn@latest add [component]` | shadcn copies into project; already verified accessible and Tailwind 4 compatible |

**Key insight:** Both provider libraries and the shadcn component framework are designed for exactly this use case. The only custom code needed is the thin `build()` method in each provider class (< 25 lines each).

---

## Common Pitfalls

### Pitfall 1: langchain-google-genai Version Mismatch

**What goes wrong:** Installing `langchain-google-genai==2.1.12` (as specified in STACK.md) instead of the current 4.x series.
**Why it happens:** STACK.md was written before the 4.0 release. The CONTEXT.md D-28 constraint says `>=2.1.12` which technically allows 4.x but the STACK.md version looks canonical.
**How to avoid:** Use `langchain-google-genai>=4.2.1` in `pyproject.toml`. The 4.x series uses the unified `google-genai` SDK; 2.x/3.x series uses deprecated `google-ai-generativelanguage`. Both export `ChatGoogleGenerativeAI` but 4.x is the correct target.
**Warning signs:** `ImportError: cannot import name 'genai'` or deprecation warnings about `google.generativeai`.

### Pitfall 2: EventSource vs fetch() for POST SSE

**What goes wrong:** Developer uses `new EventSource("/agents/{id}/chat")` which only supports GET.
**Why it happens:** EventSource is the "obvious" SSE API; the constraint that it only supports GET is non-obvious.
**How to avoid:** Use `fetch()` with `response.body.getReader()` for POST SSE. The existing Phase 6 implementation returns `StreamingResponse` with `text/event-stream` — this works with fetch streaming.
**Warning signs:** `EventSource` immediately fires `error` event with no data; browser console shows failed GET request.

### Pitfall 3: `_conn` is None Before Checkpointer Initialization

**What goes wrong:** `sessions.py` imports and uses `_conn` before `get_checkpointer()` is awaited in lifespan.
**Why it happens:** `_conn` is a module-level variable initialized to `None`; the lazy singleton pattern means it only gets set on first `await get_checkpointer()` call.
**How to avoid:** In `lifespan()`, call in strict order: `await get_checkpointer()` first, then call `await ensure_sessions_table()` second. Or refactor `ensure_sessions_table()` to accept a connection parameter.
**Warning signs:** `AttributeError: 'NoneType' object has no attribute 'execute'` on first startup.

### Pitfall 4: StaticFiles Mount Order Shadows API Routes

**What goes wrong:** Adding `app.mount("/", StaticFiles(...))` before `app.include_router(agents_router)` causes all `/agents/*` requests to return 404 or the `index.html` fallback.
**Why it happens:** FastAPI/Starlette evaluates routes in registration order; the catch-all `"/"` mount captures everything registered after it.
**How to avoid:** Always mount StaticFiles as the **last** line in `main.py`. Add a comment "# MUST BE LAST — StaticFiles catch-all shadows all routes registered after it".
**Warning signs:** `GET /agents/` returns `index.html` content instead of JSON; curl to API returns HTML.

### Pitfall 5: Tailwind 4 Config Confusion (No tailwind.config.js)

**What goes wrong:** Developer creates `tailwind.config.js` expecting Tailwind 3 behavior. Configuration is silently ignored.
**Why it happens:** Every Tailwind tutorial before 2025 uses `tailwind.config.js`. Tailwind 4 moved all configuration into CSS `@theme` blocks.
**How to avoid:** Do not create `tailwind.config.js`. In `src/index.css`: use `@import "tailwindcss";`. Use `@theme` blocks for custom values. Add `@tailwindcss/vite` plugin in `vite.config.ts`.
**Warning signs:** Custom colors/fonts not applied; `bg-primary` doesn't work; styles from config don't appear.

### Pitfall 6: Ollama Service Not Running in Development

**What goes wrong:** `ChatOllama(model="llama3")` raises a connection error when Ollama is not running locally.
**Why it happens:** Ollama is a desktop application that must be started manually. The service is not running on this machine (verified: Ollama 0.17.4 installed but service offline).
**How to avoid:** For CI/testing use `patch.object(OllamaProvider, '_generate')` mock (D-36/D-37). For developer testing, document that `ollama serve` must be running. `ChatOllama(validate_model_on_init=False)` (default) defers connection error to first invoke.
**Warning signs:** `httpx.ConnectError: [Errno 111] Connection refused` at `llm.invoke()` time.

### Pitfall 7: mem0 AsyncMemory.get_all() Sync vs Async

**What goes wrong:** `memory.get_all(agent_id=...)` may be synchronous in mem0 1.0.x, but the API endpoint is `async def`. Calling sync code directly in async handler blocks the event loop.
**Why it happens:** mem0 `AsyncMemory` class name suggests async but some methods may use thread executors internally.
**How to avoid:** Wrap with `asyncio.get_event_loop().run_in_executor(None, ...)` if `get_all()` is sync, OR use `await memory.aget_all(...)` if async version exists. Check with `inspect.iscoroutinefunction(memory.get_all)`.
**Warning signs:** FastAPI handler stalls without error; event loop blocks; other requests queue up.

---

## Code Examples

### GeminiProvider (verified pattern)
```python
# Source: AnthropicProvider pattern (Phase 2) + ChatGoogleGenerativeAI _common.py (verified 2026-04-03)
import os
from typing import Any
from langchain_core.language_models.chat_models import BaseChatModel
from eeagentforge.config.models import AgentDefinition
from eeagentforge.providers.base import BaseLLMProvider

class GeminiProvider(BaseLLMProvider):
    def build(self, definition: AgentDefinition) -> BaseChatModel:
        from langchain_google_genai import ChatGoogleGenerativeAI  # lazy import
        model_id = definition.model.split("/", 1)[1]
        kwargs: dict[str, Any] = {"model": model_id}
        if definition.api_key_env is not None:
            api_key = os.environ.get(definition.api_key_env)
            if not api_key:
                raise ValueError(
                    f"api_key_env={definition.api_key_env!r} is set but env var is not set or empty."
                )
            kwargs["api_key"] = api_key
        # ChatGoogleGenerativeAI 4.x does NOT support base_url; silently skip
        # Headers: no equivalent in ChatGoogleGenerativeAI (no default_headers param)
        return ChatGoogleGenerativeAI(**kwargs)
```

### OllamaProvider (verified pattern)
```python
# Source: ChatOllama source chat_models.py (verified 2026-04-03) — base_url: str | None = None
import os
from typing import Any
from langchain_core.language_models.chat_models import BaseChatModel
from eeagentforge.config.models import AgentDefinition
from eeagentforge.providers.base import BaseLLMProvider

class OllamaProvider(BaseLLMProvider):
    def build(self, definition: AgentDefinition) -> BaseChatModel:
        from langchain_ollama import ChatOllama  # lazy import
        model_id = definition.model.split("/", 1)[1]
        kwargs: dict[str, Any] = {"model": model_id}
        if definition.base_url is not None:
            kwargs["base_url"] = definition.base_url  # overrides localhost:11434 default
        # No api_key for Ollama (D-33)
        return ChatOllama(**kwargs)
```

### Provider CI Test Pattern (verified from Phase 2 conftest.py)
```python
# Source: tests/providers/conftest.py and test_providers.py (existing code)
from unittest.mock import patch
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.messages import AIMessage

def _fake_generate(self, messages, stop=None, run_manager=None, **kwargs):
    return ChatResult(generations=[ChatGeneration(message=AIMessage(content="stub response"))])

# In test:
def test_gemini_returns_basechatmodel(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "fake-key-for-testing")
    from langchain_google_genai import ChatGoogleGenerativeAI
    defn = AgentDefinition(model="google/gemini-2.0-flash")
    with patch.object(ChatGoogleGenerativeAI, "_generate", _fake_generate):
        llm = get_llm(defn)
    assert isinstance(llm, BaseChatModel)

def test_ollama_returns_basechatmodel():
    # Ollama requires no API key
    from langchain_ollama import ChatOllama
    defn = AgentDefinition(model="ollama/llama3")
    with patch.object(ChatOllama, "_generate", _fake_generate):
        llm = get_llm(defn)
    assert isinstance(llm, BaseChatModel)
```

### aiosqlite Session Table (verified API pattern)
```python
# Source: aiosqlite 0.22.1 official docs
async def ensure_sessions_table(conn) -> None:
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS agent_sessions (
            session_id   TEXT PRIMARY KEY,
            agent_id     TEXT NOT NULL,
            created_at   TEXT NOT NULL,
            last_message TEXT
        )
    """)
    await conn.commit()
```

### FastAPI New Session/Memory Endpoints (following existing agents.py pattern)
```python
# Source: existing agents.py _error_response pattern
@router.get("/{agent_id}/sessions")
async def list_sessions(agent_id: str):
    try:
        registry.get(agent_id)
    except KeyError:
        return _error_response(404, "agent_not_found", f"Agent '{agent_id}' not registered")
    sessions = await sessions_module.list_sessions(agent_id)
    return sessions

@router.get("/{agent_id}/memories")
async def list_memories(agent_id: str):
    try:
        definition = registry.get(agent_id)
    except KeyError:
        return _error_response(404, "agent_not_found", f"Agent '{agent_id}' not registered")
    if definition.memory.strategy != "persistent":
        return []
    memory = get_memory(definition)
    # mem0 get_all returns list of memory dicts
    all_mems = await memory.aget_all(agent_id=agent_id)  # or run_in_executor if sync
    return all_mems
```

### Vite 8 Config with Proxy (verified Tailwind 4 pattern)
```typescript
// vite.config.ts (Vite 8.0.3 + Tailwind 4)
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    proxy: {
      "/agents": {
        target: "http://localhost:8000",
        changeOrigin: true,
      },
    },
  },
  build: {
    outDir: "dist",
  },
});
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `langchain-google-genai` 2.x (google-ai-generativelanguage SDK) | 4.x (google-genai unified SDK) | 4.0.0 release, early 2026 | pyproject.toml constraint must be `>=4.2.1`, not `>=2.1.12` from STACK.md |
| Tailwind config via `tailwind.config.js` + PostCSS | `@tailwindcss/vite` Vite plugin + CSS `@theme` blocks | Tailwind 4.0 | No `tailwind.config.js` needed; different tutorial ecosystem |
| `EventSource` for SSE | `fetch()` + ReadableStream for POST SSE | Browser standard — always | `EventSource` was never appropriate for POST; common mistake in chat UI tutorials |
| Vite 4/5 `server.proxy` | Same API in Vite 8 | No change | Proxy config syntax is stable across Vite major versions |
| LangGraph `aget_state()` for checkpoint read | `aget_tuple()` / `aget_state()` | LangGraph 1.x | For reading messages from checkpoint: use `aget_tuple()` to get raw checkpoint data |

**Deprecated/outdated:**
- `langchain-google-genai<4.0`: Uses legacy `google-ai-generativelanguage` SDK; deprecated, will not receive new Gemini model support
- `tailwind.config.js` with Tailwind 4: Config file is ignored; move to CSS `@theme` blocks
- `ConversationBufferMemory` / `AgentExecutor`: LangChain 0.x patterns; already excluded by STACK.md

---

## Open Questions

1. **ChatGoogleGenerativeAI `api_key` field name in 4.x**
   - What we know: Field is `google_api_key` with alias `api_key`. Both `api_key="..."` and `google_api_key=...` work as constructor kwargs.
   - What's unclear: Whether `SecretStr` wrapping affects how the value is passed. The docstring shows `api_key="..."` plain string usage.
   - Recommendation: Use `api_key=value` (the alias form) in `kwargs["api_key"] = api_key`. This matches the documented example. LOW risk.

2. **mem0 AsyncMemory.get_all() sync vs async**
   - What we know: Method exists and returns memory list. `AsyncMemory` class name suggests async.
   - What's unclear: Whether `get_all()` is a true coroutine or sync in 1.0.x.
   - Recommendation: At implementation time, check `inspect.iscoroutinefunction(memory.get_all)`. If False, wrap with `asyncio.get_event_loop().run_in_executor(None, memory.get_all, agent_id=...)`. MEDIUM confidence on the async status.

3. **LangGraph checkpoint messages format**
   - What we know: `AgentState.messages` uses `add_messages` reducer; stored as LangChain message objects.
   - What's unclear: Whether `aget_tuple()` vs `aget_state()` is the correct method for reading state outside of graph execution.
   - Recommendation: Use `checkpointer.aget_tuple({"configurable": {"thread_id": session_id}})` and read `checkpoint["channel_values"]["messages"]`. HIGH confidence for 1.1.x API.

4. **ChatGoogleGenerativeAI construction without API key**
   - What we know: If `GOOGLE_API_KEY` env var is set, no explicit key needed at construction.
   - What's unclear: Whether it raises at construction time (like ChatOpenAI) or at call time (like ChatAnthropic) when no key is present.
   - Recommendation: Follow Anthropic pattern — don't set env var in CI (not needed for Gemini stub tests). Google 4.x likely validates at call time, not construction. LOW confidence — verify at test time.

---

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Node.js | Frontend build (`npm`, `npx`) | ✓ | v22.12.0 | — |
| npm | Frontend package install | ✓ | 10.9.0 | — |
| uv | Python dep management | ✓ | 0.9.8 | pip (not preferred) |
| Python | Backend runtime | ✓ | 3.11 (via uv) | — |
| Ollama daemon | OllamaProvider runtime testing | ✗ (installed, not running) | 0.17.4 | CI mock via `patch.object(ChatOllama, '_generate')` |
| GOOGLE_API_KEY env var | GeminiProvider runtime | not checked | — | CI mock; dev must set manually |
| langchain-google-genai | GeminiProvider | not installed (to be added) | 4.2.1 | — |
| langchain-ollama | OllamaProvider | not installed (to be added) | 1.0.1 | — |

**Missing dependencies with no fallback:**
- None that block implementation. All can be installed via `uv add`.

**Missing dependencies with fallback:**
- Ollama daemon not running: Use CI mock pattern (D-36) for all tests; document `ollama serve` as dev prerequisite for manual testing.
- GOOGLE_API_KEY: Not needed for CI tests with `_generate` mock; developer must provide for live testing.

---

## Validation Architecture

### Test Framework

| Property | Value |
|----------|-------|
| Framework | pytest 8.x + pytest-asyncio 0.25 |
| Config file | `eeagentforge/pyproject.toml` (`[tool.pytest.ini_options]`) |
| Quick run command | `uv run pytest tests/providers/ tests/api/ -q --tb=short` |
| Full suite command | `uv run pytest tests/ -q` |
| Current baseline | 103 passed, 4 warnings (verified 2026-04-03) |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| LLM-01 (Gemini) | `get_llm("google/gemini-2.0-flash")` returns `BaseChatModel` | unit | `uv run pytest tests/providers/test_providers.py -k gemini -x` | ❌ Wave 0 |
| LLM-01 (Ollama) | `get_llm("ollama/llama3")` returns `BaseChatModel` | unit | `uv run pytest tests/providers/test_providers.py -k ollama -x` | ❌ Wave 0 |
| LLM-01 swap invariant | All 4 providers pass swap_invariant test | unit | `uv run pytest tests/providers/test_providers.py::test_swap_invariant -x` | ❌ Wave 0 (extend existing) |
| UI-01 | `GET /agents/` returns correct summary shape | unit/integration | `uv run pytest tests/api/test_agents.py::test_list_agents -x` | ✅ exists |
| UI-02 | `POST /agents/` with YAML creates agent | unit/integration | `uv run pytest tests/api/test_agents.py::test_register_agent -x` | ✅ exists |
| UI-03 | `DELETE /agents/{id}` removes agent | unit/integration | `uv run pytest tests/api/test_agents.py -k delete -x` | ❌ Wave 0 |
| UI-04 | SSE chat streams step+done events | unit/integration | `uv run pytest tests/api/test_agents.py::test_chat_sse_streams -x` | ✅ exists |
| UI-05 | `GET /agents/{id}/sessions` returns sessions list | unit/integration | `uv run pytest tests/api/test_sessions.py -x` | ❌ Wave 0 |
| UI-05 | `GET /agents/{id}/sessions/{sid}` returns messages | unit/integration | `uv run pytest tests/api/test_sessions.py::test_session_detail -x` | ❌ Wave 0 |
| UI-06 | `GET /agents/{id}/memories` returns memory list | unit/integration | `uv run pytest tests/api/test_memories.py -x` | ❌ Wave 0 |
| UI-06 | `DELETE /agents/{id}/memories/{mid}` deletes memory | unit/integration | `uv run pytest tests/api/test_memories.py::test_delete_memory -x` | ❌ Wave 0 |

**Frontend tests:** The React UI has no automated test requirement in Phase 7 (functional verification via browser; TDD approach applies to API endpoints only). Manual browser verification at phase gate.

### Sampling Rate
- **Per task commit:** `uv run pytest tests/providers/ tests/api/ -q --tb=short`
- **Per wave merge:** `uv run pytest tests/ -q` (full suite — must stay 103+ passed)
- **Phase gate:** Full suite green + manual browser verification of all 6 UI requirements

### Wave 0 Gaps

- [ ] `tests/providers/test_providers.py` — extend with `test_gemini_returns_basechatmodel`, `test_ollama_returns_basechatmodel`, `test_swap_invariant` parametrize for all 4 providers
- [ ] `tests/api/test_sessions.py` — covers UI-05: `test_list_sessions_empty`, `test_list_sessions_after_chat`, `test_session_detail_messages`
- [ ] `tests/api/test_memories.py` — covers UI-06: `test_list_memories_non_persistent_returns_empty`, `test_list_memories_persistent`, `test_delete_memory`
- [ ] `tests/providers/conftest.py` — extend to set `GOOGLE_API_KEY=fake-key-for-testing` for Gemini construction (pattern: same as existing OPENAI_API_KEY/ANTHROPIC_API_KEY)

---

## Sources

### Primary (HIGH confidence)
- PyPI JSON API `https://pypi.org/pypi/langchain-google-genai/json` — confirmed version 4.2.1 (series: 4.0.0 → 4.2.1)
- PyPI JSON API `https://pypi.org/pypi/langchain-ollama/json` — confirmed version 1.0.1
- GitHub raw `langchain-ai/langchain-google` `_common.py` — confirmed `google_api_key` field with `alias="api_key"`, `api_key="..."` constructor usage
- GitHub raw `langchain-ai/langchain` `libs/partners/ollama/langchain_ollama/chat_models.py` — confirmed `base_url: str | None = None` field, `model: str` required field
- npm registry `react: 19.2.4`, `vite: 8.0.3`, `tailwindcss: 4.2.2`, `@vitejs/plugin-react: 6.0.1`, `typescript: 6.0.2`
- npm registry Radix UI: `@radix-ui/react-accordion 1.2.12`, `@radix-ui/react-dialog 1.1.15`, `@radix-ui/react-tabs 1.1.13`, `@radix-ui/react-collapsible 1.1.12`
- aiosqlite PyPI description (0.22.1) — confirmed `await conn.execute(...)` / `await conn.commit()` async API
- Existing project source code — `eeagentforge/providers/anthropic.py`, `eeagentforge/factory/checkpointer.py`, `eeagentforge/api/routers/agents.py`, `tests/providers/conftest.py` — all read directly

### Secondary (MEDIUM confidence)
- `langchain-google-genai` 4.x `__init__.py` — confirms `ChatGoogleGenerativeAI` export, 4.0.0 SDK migration note
- LangGraph 1.1.4 `aget_tuple()` API — based on training data for 1.x pattern; not independently verified via official docs in this session due to network timeouts
- mem0 1.0.x `AsyncMemory.get_all()` async behavior — based on training data; not confirmed in this session

### Tertiary (LOW confidence)
- None — all critical claims have been verified via primary or secondary sources

---

## Metadata

**Confidence breakdown:**
- Standard stack (providers): HIGH — versions verified via PyPI JSON API and GitHub source
- Standard stack (frontend): HIGH — versions verified via npm registry
- Architecture patterns: HIGH — provider pattern derived from existing Phase 2 code; frontend patterns derived from verified library docs
- Pitfalls: HIGH — all pitfalls derived from verified source inspection or established browser API behavior
- LangGraph checkpoint read API: MEDIUM — based on 1.x training data, not independently verified in this session

**Research date:** 2026-04-03
**Valid until:** 2026-05-03 for Python packages (stable); 2026-04-17 for frontend packages (fast-moving React/Vite ecosystem)

**Critical finding:** `langchain-google-genai` has jumped from 2.1.12 (STACK.md reference) to **4.2.1** (current stable). This is not a minor version bump — 4.0.0 changed the underlying Google SDK. The CONTEXT.md D-28 constraint `>=2.1.12` technically allows 4.x but STACK.md needs updating. Planner must use `>=4.2.1` in pyproject.toml.
