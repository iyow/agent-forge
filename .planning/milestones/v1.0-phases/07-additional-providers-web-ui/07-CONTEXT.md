# Phase 7: Additional Providers + Web UI - Context

**Gathered:** 2026-04-03
**Status:** Ready for planning

<domain>
## Phase Boundary

Deliver a browser-based management interface and add Gemini and Ollama as additional LLM providers.

Developers can list, create, delete, and test agents through a React UI served by FastAPI. The UI also exposes session history (UI-05) and long-term memory view with deletion (UI-06). Gemini and Ollama providers plug into the existing `BaseLLMProvider` pattern — changing `model: google/gemini-2.0-flash` or `model: ollama/llama3` in YAML activates them with zero code changes.

**In scope:** React frontend (Vite + Tailwind 4 + shadcn/ui), FastAPI StaticFiles serving, 4 new API endpoints (sessions list, session detail, memories list, memory delete), `GeminiProvider` + `OllamaProvider` classes, CORS tightening for dev workflow.

**Out of scope:** Token-level streaming (打字机效果 — v2+), multi-user auth (v1 single-user), production CORS hardening beyond dev origins, Ollama model management (pull/list), Azure OpenAI (v2+).

</domain>

<decisions>
## Implementation Decisions

### UI Layout and Navigation
- **D-01:** Single-page sidebar Dashboard (no React Router / multi-route). Left sidebar lists all registered agents; clicking an agent loads its detail in the right main panel.
- **D-02:** Right main panel has 3 tabs per agent: **Chat**, **History**, **Memory**. Default tab is Chat.
- **D-03:** Sidebar also has a "+" button to open a Create Agent dialog (YAML editor). Header area shows agent name + model badge when an agent is selected.

### UI-01: Agent List
- **D-04:** Sidebar card shows: agent name, model string, tool count badge, memory strategy badge. Clicking a card selects the agent and loads its detail panel.
- **D-05:** Data source: existing `GET /agents/` endpoint (already implemented in Phase 6).

### UI-02: Create Agent
- **D-06:** Modal dialog with a YAML textarea editor. User writes YAML, clicks "Register" which calls `POST /agents/` with `yaml_content`. Inline error display below textarea on 422/409 responses.
- **D-07:** Confirmed by ROADMAP success criteria 2: "writing YAML in the UI" — not a field-by-field form.

### UI-03: Delete Agent
- **D-08:** Delete button in the sidebar card (or in the detail panel header). Confirmation dialog before DELETE. Calls `DELETE /agents/{agent_id}` on confirm.

### UI-04: Chat Test Interface (Streaming)
- **D-09:** Chat input at the bottom of the Chat tab. Send on Enter or button click. Clears input after send.
- **D-10:** SSE stream displayed as **per-step collapsible cards**. Each card header shows: step number, tool_name (or "Final Answer" if tool_name is null). Expanded view shows: reasoning text, tool_input (JSON-formatted), observation.
- **D-11:** Cards default to **collapsed** for tool-call steps, **expanded** for final answer step.
- **D-12:** Step-level SSE only (uses existing Phase 6 `step` and `done` events). No token-level streaming in v1.
- **D-13:** `session_id` persisted in React state between sends — same session resumes conversation (multi-turn). "New conversation" button clears session_id to start fresh.
- **D-14:** Session_id from `done` event stored in component state; passed in subsequent `POST /agents/{id}/chat` request body.

### UI-05: Conversation History
- **D-15:** New API endpoints (Phase 7 adds):
  - `GET /agents/{agent_id}/sessions` — returns list of `{session_id, created_at, last_message_preview}` for that agent
  - `GET /agents/{agent_id}/sessions/{session_id}` — returns full message list for a session (user + assistant messages)
- **D-16:** Session metadata stored in a new `agent_sessions` SQLite table in the same DB file as the checkpointer (`.checkpoints/agents.db`). The chat endpoint writes a row when a **new** session is created (first call with that session_id). Schema: `(session_id TEXT PK, agent_id TEXT, created_at TEXT, last_message TEXT)`.
- **D-17:** Session detail fetches full conversation from LangGraph checkpointer state (`messages` field in `AgentState`).
- **D-18:** History tab UI: session list (left column, sorted by created_at desc), selected session's messages (right column, user messages right-aligned / assistant messages left-aligned).

### UI-06: Long-term Memory View + Delete
- **D-19:** New API endpoints (Phase 7 adds):
  - `GET /agents/{agent_id}/memories` — returns list of `{memory_id, memory_text, created_at}` for that agent (calls mem0 `get_all(agent_id=...)`)
  - `DELETE /agents/{agent_id}/memories/{memory_id}` — deletes single memory entry (calls mem0 `delete(memory_id=...)`)
- **D-20:** Memory tab UI: table with columns (memory text, date). Each row has a delete icon button. Empty state: "No memories yet — run some conversations with persistent memory strategy."
- **D-21:** Memory tab only shown for agents with `memory.strategy == "persistent"`. For other strategies, show an info message: "This agent does not use persistent memory."

### Gemini Provider (LLM-V2-01 early)
- **D-22:** `eeagentforge/providers/gemini.py` → `GeminiProvider(BaseLLMProvider)` with `build(definition) -> BaseChatModel`.
- **D-23:** Uses `langchain-google-genai` package (`ChatGoogleGenerativeAI`). NOT the raw `google-generativeai` SDK inside LangGraph nodes.
- **D-24:** Wildcard: any `google/{model_id}` string is accepted. No hardcoded model whitelist. `model_id` is passed directly to `ChatGoogleGenerativeAI(model=model_id)`.
- **D-25:** API key: `api_key_env` field from `AgentDefinition` (default `GOOGLE_API_KEY`). The provider reads `os.environ.get(api_key_env or "GOOGLE_API_KEY")`.
- **D-26:** `base_url` and `headers` pass-through if set (same pattern as AnthropicProvider and OpenAIProvider).
- **D-27:** Add `"google": GeminiProvider()` to `PROVIDERS` dict in `registry.py`.
- **D-28:** Add `langchain-google-genai>=2.1.12` to `pyproject.toml`.

### Ollama Provider
- **D-29:** `eeagentforge/providers/ollama.py` → `OllamaProvider(BaseLLMProvider)`.
- **D-30:** Uses `langchain-ollama` package (`ChatOllama`). NOT the `ollama` PyPI package (no LangChain compatibility).
- **D-31:** Wildcard: any `ollama/{model_id}` string accepted. `model_id` passed to `ChatOllama(model=model_id)`.
- **D-32:** Default base_url: `http://localhost:11434`. Overridden by `AgentDefinition.base_url` if set (reuses existing Phase 2 field — no schema changes needed).
- **D-33:** No API key required for Ollama.
- **D-34:** Add `"ollama": OllamaProvider()` to `PROVIDERS` dict in `registry.py`.
- **D-35:** Add `langchain-ollama` to `pyproject.toml` (verify current version on PyPI at implementation time).

### CI Testing for New Providers
- **D-36:** Same mock/stub pattern as Phase 2: `patch.object(GeminiProvider, '_generate')` returns deterministic `AIMessage`. No real API keys or running Ollama process required in CI.
- **D-37:** Tests verify: `get_llm()` returns `BaseChatModel` instance for `google/gemini-2.0-flash` and `ollama/llama3`, `.invoke()` returns `AIMessage`, swap invariant holds across all 4 providers (Anthropic, OpenAI, Gemini, Ollama).

### Frontend Dev Workflow + Build
- **D-38:** Frontend source lives at `eeagentforge/frontend/` (inside the project, not a separate repo). Output: `eeagentforge/frontend/dist/`.
- **D-39:** Dev workflow: `vite dev` on port 5173 with proxy in `vite.config.ts`:
  ```ts
  server: { proxy: { '/agents': 'http://localhost:8000' } }
  ```
- **D-40:** Production: FastAPI mounts `frontend/dist/` as `StaticFiles` at `/` (with `html=True` for SPA fallback). This mount is added AFTER all API routers are registered to avoid shadowing API routes.
- **D-41:** CORS: keep `allow_origins=["*"]` for v1 developer-tool simplicity. No change from Phase 6.

### Claude's Discretion
- Exact shadcn/ui component choices (Accordion for step cards, Sheet or Dialog for create modal, etc.)
- Whether sessions endpoint queries SQLite directly via `aiosqlite` or wraps LangGraph's `alist()` API
- Whether `frontend/` uses TypeScript or plain JavaScript (TypeScript recommended)
- Exact `vite.config.ts` content
- Whether to add `langchain-ollama` version constraint based on PyPI at implementation time

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Phase Contracts (Inputs to Phase 7)

- `.planning/phases/06-fastapi-api-streaming/06-CONTEXT.md` — Existing 6 API endpoints (D-01 to D-16); SSE event format (`step` / `done`); error response format (D-15); CORS config (D-16); deferred items now implemented in Phase 7
- `.planning/phases/05-agent-factory-session-manager/05-CONTEXT.md` — `AgentRegistry` interface; `arun()` 3-tuple return; `session_id` = LangGraph `thread_id`; checkpointer at `.checkpoints/agents.db`
- `.planning/phases/04-memory-integration/04-CONTEXT.md` — mem0 memory module; `get_memory(definition)` factory; agent_id isolation; deferred "Memory management UI" now implemented
- `.planning/phases/02-llm-provider-abstraction/02-CONTEXT.md` — `BaseLLMProvider` ABC contract; `build(definition) -> BaseChatModel`; `PROVIDERS` dict extension pattern; CI mock pattern

### Source Files (Integration Points)

- `eeagentforge/eeagentforge/providers/registry.py` — `PROVIDERS` dict; add `"google"` and `"ollama"` entries here
- `eeagentforge/eeagentforge/providers/base.py` — `BaseLLMProvider` ABC; new providers subclass this
- `eeagentforge/eeagentforge/providers/anthropic.py` — Reference implementation of `BaseLLMProvider.build()` with `base_url`, `api_key_env`, `headers` handling
- `eeagentforge/eeagentforge/api/main.py` — FastAPI app; StaticFiles mount goes here (after routers)
- `eeagentforge/eeagentforge/api/routers/agents.py` — Existing 6 routes; new history/memory routes extend this file or a new router
- `eeagentforge/eeagentforge/memory/manager.py` — `get_memory(definition)` and `TOP_K`; mem0 `AsyncMemory` API surface for `get_all()` / `delete()`
- `eeagentforge/eeagentforge/factory/checkpointer.py` — `get_checkpointer()` singleton; `.checkpoints/agents.db` path; Phase 7 sessions table co-located in same DB

### Requirements

- `.planning/REQUIREMENTS.md` §UI-01–06 — All 6 UI acceptance criteria
- `.planning/ROADMAP.md` §Phase 7 — 5 success criteria defining "done"

### Technology Stack

- `.planning/research/STACK.md` §LLM Provider Layer — `langchain-google-genai ^2.1.12`, `langchain-ollama` (verify version); `BaseChatModel` contract
- `.planning/research/STACK.md` §What NOT to Use — `ollama` PyPI package forbidden (no LangChain compat); `openai` SDK directly in nodes forbidden
- `.planning/research/STACK.md` §Web UI — React 19, Vite 6, Tailwind 4, shadcn/ui; FastAPI StaticFiles for production serving; `allow_origins=["*"]` → specific origin in dev

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets

- `eeagentforge/providers/anthropic.py` — Pattern for `base_url`, `api_key_env`, `headers` handling; `GeminiProvider` and `OllamaProvider` should mirror this structure
- `eeagentforge/api/routers/agents.py` — `_error_response()` helper; existing 6 route patterns; new history/memory routes follow the same `_error_response(404, ...)` guard pattern
- `eeagentforge/factory/checkpointer.py` — `get_checkpointer()` returns `AsyncSqliteSaver` connected to `.checkpoints/agents.db`; Phase 7 sessions table shares this DB
- `eeagentforge/memory/manager.py` — `get_memory(definition)` returns `AsyncMemory`; `AsyncMemory.get_all(agent_id=...)` and `AsyncMemory.delete(memory_id=...)` are the mem0 calls needed for UI-06
- `tests/providers/conftest.py` — `patch.object(ProviderClass, '_generate')` mock pattern; Gemini/Ollama tests copy this setup
- `tests/api/conftest.py` — `stub_astream` fixture and ASGITransport pattern for FastAPI test client; new history/memory tests extend this

### Established Patterns

- Provider class: stateless, no `__init__` args, `build(definition)` is the only method
- `PROVIDERS` dict routing: add one entry + one new module — no `if/elif` chains anywhere outside `registry.py`
- Lazy imports for optional deps (mem0, etc.) — follow same pattern for `langchain-google-genai` and `langchain-ollama`
- Pydantic v2 `BaseModel` + `ConfigDict(extra='forbid')` — continue for any new API request/response schemas
- Async-first: new API endpoints must be `async def`; mem0 `get_all()` / `delete()` may be sync — wrap with `asyncio.get_event_loop().run_in_executor()` if needed

### Integration Points

- `pyproject.toml`: add `langchain-google-genai>=2.1.12`, `langchain-ollama` (verify version)
- `eeagentforge/api/main.py`: `app.mount("/", StaticFiles(...), name="static")` — must come LAST after `app.include_router(agents_router)` and any new router registrations
- New sessions router or extended agents router: 2 new endpoints for sessions, 2 for memories
- `eeagentforge/factory/checkpointer.py` or new `sessions.py` module: `agent_sessions` table creation on startup; insert row on new chat
- `eeagentforge/api/routers/agents.py` chat endpoint: write session metadata to `agent_sessions` table when `req.session_id is None` (new session creation)

</code_context>

<specifics>
## Specific Ideas

- Sidebar dashboard feel: similar to Linear or Vercel dashboard — clean, minimal, functional. Not a consumer chat UI. Developer tooling aesthetic.
- Step cards in chat: the collapsible pattern should feel like GitHub Actions step logs — each step has a header with status indicator (tool name or "Answer"), click to expand details.
- Memory delete should have a brief undo/confirmation pattern — either an inline "Are you sure?" or just a spinner then refresh list.
- The `agent_sessions` SQLite table approach is simpler than trying to reverse-engineer thread_ids from LangGraph's checkpointer schema. Avoids depending on internal LangGraph DB structure.

</specifics>

<deferred>
## Deferred Ideas

- **Token-level streaming** (打字机效果) — requires `astream_events()` filtering `on_llm_new_token`, deferred to v2
- **Session delete** — UI-05 is view-only for sessions; deleting a session (checkpointer + sessions table) is v2
- **Production CORS hardening** — keep `allow_origins=["*"]` for v1 developer tool; tighten in production deployment docs
- **Ollama model management** (list/pull models via Ollama API) — out of v1 scope; developer manages Ollama separately
- **Azure OpenAI provider** — LLM-V2-02 in requirements; v2 milestone
- **Memory search in UI** — search/filter memories by keyword; v2 UX enhancement
- **Mobile-responsive UI** — out-of-scope per REQUIREMENTS.md "Web 优先"; v2

</deferred>

---

*Phase: 07-additional-providers-web-ui*
*Context gathered: 2026-04-03*
