# Phase 6: FastAPI API + Streaming — Research

**Researched:** 2026-04-02
**Domain:** FastAPI, SSE streaming, async REST API, LangGraph integration
**Confidence:** HIGH

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

- **D-01:** 6 REST endpoints: `GET /agents`, `GET /agents/{agent_id}`, `POST /agents`, `DELETE /agents/{agent_id}`, `POST /agents/{agent_id}/chat`, `GET /docs` (auto-generated)
- **D-02:** Chat endpoint returns `text/event-stream` SSE response
- **D-03:** Two SSE event types only: `step` and `done`
- **D-04:** SSE event data format — `step` carries StepLog fields; `done` carries `answer`, `session_id`, `total_steps`
- **D-05:** SSE implementation: `astream_events()` filtering `on_chain_end`/`on_tool_end`, OR `arun()` + per-step queue. Claude chooses (see Discretion).
- **D-06:** If client disconnects, `arun()` runs to completion and discards result. No cancellation logic in v1.
- **D-07:** Chat request body: `{"message": "...", "session_id": null}` — `session_id` optional
- **D-08:** `done` event returns `session_id`; client uses it for subsequent multi-turn calls
- **D-09:** No server-side session→agent_id mapping. Caller guarantees same agent_id for same session.
- **D-10:** `POST /agents` body: `{"yaml_content": "..."}` — JSON-wrapped YAML string
- **D-11:** Success response: 201 Created + AgentDefinition JSON
- **D-12:** Duplicate agent_id: 409 Conflict
- **D-13:** FastAPI lifespan (`@asynccontextmanager lifespan`) scans `agents/` at startup
- **D-14:** `AGENTS_DIR` env var, defaults to `"agents"`
- **D-15:** Uniform error JSON: `{"error": {"code": "...", "message": "...", "details": null}}`
- **D-16:** CORS: `allow_origins=["*"]` in Phase 6 (tightened in Phase 7)

### Claude's Discretion

- SSE adapter strategy: expose `astream()` on `AgentRuntime` (clean, AsyncGenerator) vs. call `graph.astream_events()` directly inside FastAPI route (fewer changes)
- Pydantic schema naming convention (`ChatRequest`, `AgentListResponse`, etc.)
- FastAPI app module organization: single `main.py` vs. `routers/` directory
- uvicorn startup script location: `main.py` bottom vs. standalone command

### Deferred Ideas (OUT OF SCOPE)

- LLM token-level streaming (per-token typing effect) — Phase 7 or v2
- Client disconnect cancellation logic — v2
- Session history query endpoint — Phase 7
- Static file serving for React build — Phase 7
- Production CORS tightening — Phase 7
- `top_k` YAML configurability — carried from Phase 4 deferral
</user_constraints>

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| API-01 | `POST /agents/{agent_id}/chat` sends message, receives response | FastAPI async route + `await runtime.arun()` + SSE StreamingResponse |
| API-02 | `GET /agents` returns JSON list of all registered agents with model and tool count | `registry.list_all()` → Pydantic response model serialization |
| API-03 | `POST /agents` with YAML body registers and activates new agent without server restart | `registry.register()` from in-memory YAML string → 201 Created |
| API-04 | Chat endpoint streams tokens via SSE, visible in `curl --no-buffer` | FastAPI `StreamingResponse(content=generator, media_type="text/event-stream")` pattern |
| API-05 | `/docs` shows auto-generated OpenAPI documentation | FastAPI default behavior — zero configuration needed |
</phase_requirements>

---

## Summary

Phase 6 wires the existing `AgentFactory`, `AgentRegistry`, and `AgentRuntime` into a FastAPI application. The core technical work divides into three areas: (1) the REST CRUD endpoints for agent management, (2) the SSE streaming chat endpoint, and (3) test infrastructure using `httpx.AsyncClient` with the ASGI transport.

The FastAPI stack is not yet installed in the project's `uv` environment. Four packages must be added to `pyproject.toml`: `fastapi`, `uvicorn[standard]`, `python-multipart`, and `pydantic-settings`. The `httpx` package (0.28.1) is already in the lock file as a transitive dependency of `langchain-anthropic`; it will be promoted to a direct dev dependency for testing.

The SSE chat endpoint is the most complex piece. The current `AgentRuntime.arun()` collects all `StepLog` records and returns them after the full run completes — it does not yield them incrementally. To satisfy D-04 (streaming step events as they happen), the implementation must add an `astream()` method to `AgentRuntime` that yields `StepLog` objects as each reasoning node completes, using LangGraph's `astream_events()` API.

**Primary recommendation:** Add `AgentRuntime.astream()` returning `AsyncGenerator[StepLog, None]` via `graph.astream_events()` filtered to `on_chain_end` events from `reason_node`. The FastAPI chat route consumes this generator and emits SSE frames. This is cleaner than a background task + queue and keeps the streaming logic inside the runtime layer where it belongs.

---

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| fastapi | ^0.135.2 | REST API framework with async-native routing | Async-first; Pydantic v2 native; auto OpenAPI; pairs directly with LangGraph's async API |
| uvicorn[standard] | ^0.42.0 | ASGI server with uvloop | Standard FastAPI runner; `[standard]` extras add `uvloop` (2-3x async throughput on macOS/Linux) |
| pydantic-settings | ^2.11.0 | Env var loading with type safety | `BaseSettings` provides typed `AGENTS_DIR`, `CHECKPOINTS_DB_PATH` env vars with validation |
| python-multipart | ^0.0.20 | Multipart form data parsing | FastAPI requires this for `Form(...)` params; install even if not used yet to prevent import errors |
| httpx | ^0.28.1 | ASGI test client | Already in lock as transitive dep; `httpx.AsyncClient(app=app, base_url="http://test")` is the standard FastAPI async test pattern |

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| anyio | ^4.13.0 | Async utility (already in lock) | Used by `httpx.AsyncClient` for streaming test assertions |
| starlette | (fastapi dep) | ASGI primitives, `StreamingResponse` | Accessed via `fastapi.responses.StreamingResponse` — no direct install needed |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| `StreamingResponse` | `sse-starlette` (EventSourceResponse) | `sse-starlette` adds a clean `EventSourceResponse` wrapper but is a third-party dep. Using raw `StreamingResponse` with `text/event-stream` + SSE-formatted generator is sufficient for v1 and avoids an extra dependency. |
| `httpx.AsyncClient` (tests) | `fastapi.testclient.TestClient` | `TestClient` is sync and cannot consume SSE streams without blocking. `httpx.AsyncClient` with ASGI transport handles streaming responses properly. |

**Installation (add to pyproject.toml dependencies):**
```bash
cd eeagentforge
uv add "fastapi>=0.135.2"
uv add "uvicorn[standard]>=0.42.0"
uv add "pydantic-settings>=2.11.0"
uv add "python-multipart>=0.0.20"
uv add --dev "httpx>=0.28.1"
```

**Version verification:** `httpx` 0.28.1 is confirmed in `uv.lock` as a transitive dep. `pydantic-settings` 2.13.1 is available (confirmed via PyPI). `fastapi`, `uvicorn`, `python-multipart` versions from CLAUDE.md stack doc (MEDIUM confidence — network unavailable for live PyPI check during this research session; values from CLAUDE.md §API Layer are authoritative for this project).

---

## Architecture Patterns

### Recommended Project Structure

```
eeagentforge/
├── eeagentforge/
│   ├── api/
│   │   ├── __init__.py          # empty — marks package
│   │   ├── main.py              # FastAPI app instance, lifespan, CORSMiddleware
│   │   ├── routers/
│   │   │   ├── __init__.py
│   │   │   └── agents.py        # all 6 routes on APIRouter(prefix="/agents")
│   │   └── schemas.py           # Pydantic request/response models
│   ├── factory/                 # existing Phase 5
│   ├── runtime/
│   │   ├── agent.py             # AgentRuntime — add astream() here
│   │   └── ...
│   └── ...
└── tests/
    └── api/
        ├── __init__.py
        ├── conftest.py          # app fixture, async_client fixture
        └── test_agents.py       # all API endpoint tests
```

**Rationale for `routers/` split:** All 6 routes are on the same resource (`/agents`). A single `routers/agents.py` keeps them grouped without over-engineering. `main.py` stays thin (app init, lifespan, middleware). `schemas.py` isolates Pydantic models from routing logic.

### Pattern 1: FastAPI Lifespan (Startup/Shutdown)

**What:** The `asynccontextmanager`-based lifespan pattern scans `agents/` at startup and warms the checkpointer connection. This is the current FastAPI best practice — the deprecated `@app.on_event("startup")` must not be used.

**When to use:** Always in v1 — single startup scan satisfies D-13/D-14.

```python
# Source: FastAPI docs + D-13/D-14 from 06-CONTEXT.md
from contextlib import asynccontextmanager
from fastapi import FastAPI
from eeagentforge.factory import registry, get_checkpointer
from eeagentforge.api.settings import settings

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: scan agents directory + warm checkpointer
    registry.scan_dir(settings.agents_dir)
    await get_checkpointer()
    yield
    # Shutdown: no cleanup needed (checkpointer connection held for process lifetime)

app = FastAPI(title="eeAgentForge API", version="0.1.0", lifespan=lifespan)
```

### Pattern 2: Settings via pydantic-settings

**What:** `BaseSettings` subclass reads env vars with typed defaults.

```python
# Source: pydantic-settings docs + D-14 from 06-CONTEXT.md
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    agents_dir: str = "agents"
    checkpoints_db_path: str = ".checkpoints/agents.db"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

settings = Settings()
```

### Pattern 3: SSE Streaming Chat Endpoint

**What:** `StreamingResponse` with `text/event-stream` media type. The generator yields SSE-formatted strings from `AgentRuntime.astream()`.

**SSE wire format (must match exactly for browser EventSource compatibility):**
```
event: step\ndata: {...}\n\n
event: done\ndata: {...}\n\n
```
Each event is terminated by a blank line (`\n\n`). The `event:` line names the event type. The `data:` line carries the JSON payload.

```python
# Source: FastAPI StreamingResponse docs + D-02/03/04 from 06-CONTEXT.md
import json
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from eeagentforge.api.schemas import ChatRequest, ErrorDetail
from eeagentforge.factory import registry, get_checkpointer, AgentFactory

router = APIRouter(prefix="/agents", tags=["agents"])

@router.post("/{agent_id}/chat")
async def chat(agent_id: str, req: ChatRequest):
    try:
        definition = registry.get(agent_id)
    except KeyError:
        raise HTTPException(status_code=404, detail={"code": "agent_not_found",
            "message": f"Agent '{agent_id}' not registered", "details": None})

    checkpointer = await get_checkpointer()
    runtime = AgentFactory.build_from_definition(definition, checkpointer=checkpointer)

    async def event_generator():
        from langchain_core.messages import HumanMessage
        step_count = 0
        async for step_log in runtime.astream(
            [HumanMessage(content=req.message)],
            session_id=req.session_id,
        ):
            step_count += 1
            payload = {
                "step": step_log.step,
                "reasoning": step_log.reasoning,
                "tool_name": step_log.tool_name,
                "tool_input": step_log.tool_input,
                "observation": step_log.observation,
                "duration_ms": step_log.duration_ms,
                "timestamp": step_log.timestamp.isoformat(),
            }
            yield f"event: step\ndata: {json.dumps(payload)}\n\n"

        # done event — retrieve final answer and session_id from arun() or internal state
        # Note: astream() must yield session_id as the final item or as a sentinel
        yield f"event: done\ndata: {json.dumps({'answer': '...', 'session_id': '...', 'total_steps': step_count})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")
```

**NOTE:** The `done` event's `answer` and `session_id` fields require that `astream()` either (a) yields a terminal sentinel carrying the final answer, or (b) the caller calls `arun()` internally and the generator is a wrapper. See Pitfall 4 for the recommended implementation strategy.

### Pattern 4: AgentRuntime.astream() Implementation via astream_events()

**What:** Add `astream()` to `AgentRuntime` that yields `StepLog` objects by hooking LangGraph's `astream_events()` API.

```python
# Source: LangGraph 1.x astream_events() API + 06-CONTEXT.md D-05
import uuid
from typing import AsyncGenerator
from langchain_core.messages import HumanMessage

async def astream(
    self,
    messages: list[BaseMessage],
    session_id: str | None = None,
) -> AsyncGenerator[StepLog, None]:
    """Yield StepLog after each reasoning step via LangGraph astream_events()."""
    if session_id is None:
        session_id = str(uuid.uuid4())

    config = {
        "recursion_limit": self._definition.max_steps * 3,
        "configurable": {"thread_id": session_id},
    }

    async for event in self._graph.astream_events(
        {"messages": list(messages), "steps": 0, "logs": []},
        config=config,
        version="v2",   # LangGraph 1.x uses version="v2" for astream_events
    ):
        kind = event.get("event")
        # reason_node emits on_chain_end when it finishes a step
        if kind == "on_chain_end" and event.get("name") == "reason_node":
            output = event.get("data", {}).get("output", {})
            logs: list[StepLog] = output.get("logs", [])
            if logs:
                yield logs[-1]   # yield the most recently appended StepLog
```

**Key detail:** `astream_events(version="v2")` is required for LangGraph 1.x — the `version` parameter selects the event schema. Omitting it triggers a deprecation warning and may change event shapes in future releases.

### Pattern 5: Uniform Error Response

**What:** FastAPI custom exception handler raises consistent `{"error": {...}}` structure for all 4xx/5xx responses.

```python
# Source: FastAPI exception handlers docs + D-15 from 06-CONTEXT.md
from fastapi import Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={"error": {"code": "validation_error",
                           "message": str(exc), "details": exc.errors()}},
    )
```

### Pattern 6: CORS Middleware

```python
# Source: FastAPI docs + D-16 from 06-CONTEXT.md
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

### Pattern 7: httpx.AsyncClient for SSE Test

```python
# Source: httpx ASGI transport docs — standard FastAPI async test pattern
import pytest
import httpx
from eeagentforge.api.main import app

@pytest.fixture
async def async_client():
    async with httpx.AsyncClient(
        app=app,
        base_url="http://test",
    ) as client:
        yield client

async def test_chat_sse_streams(async_client, stub_runtime):
    """Verify SSE stream emits at least one step event and a done event."""
    async with async_client.stream(
        "POST",
        "/agents/echo-agent/chat",
        json={"message": "hello", "session_id": None},
    ) as response:
        assert response.status_code == 200
        assert "text/event-stream" in response.headers["content-type"]
        events = []
        async for line in response.aiter_lines():
            if line.startswith("event: "):
                events.append(line[7:])
        assert "done" in events
```

### Anti-Patterns to Avoid

- **`@app.on_event("startup")`:** Deprecated since FastAPI 0.93. Always use lifespan context manager.
- **`TestClient` for SSE tests:** `TestClient` is synchronous and consumes SSE as a single blocking response. Use `httpx.AsyncClient` with `.stream()`.
- **Creating `AgentRuntime` inside router module scope:** Runtime should be created per-request (routes are stateless), not at module import time. Module-scope creation triggers LLM construction at import.
- **Calling `registry.get()` inside event generator:** Get the definition before entering the generator. Exceptions inside async generators produce unhelpful 200-status partial SSE responses.
- **`json.dumps(dataclasses.asdict(step_log))` with datetime:** `datetime` objects are not JSON-serializable by default. Use `step_log.timestamp.isoformat()` explicitly, or use a Pydantic `StepLogResponse` model with `model_dump(mode='json')` for automatic datetime serialization.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| SSE wire format | Custom string builder | `f"event: {name}\ndata: {json.dumps(payload)}\n\n"` | The format is 3 lines. Any helper library adds more complexity than the format itself. |
| OpenAPI docs | Hand-written YAML/JSON | FastAPI auto-generation at `/docs` and `/redoc` | FastAPI reads Pydantic schemas and route decorators — zero configuration needed (API-05). |
| Env var loading | `os.environ.get()` calls scattered | `pydantic-settings BaseSettings` | Type coercion, `.env` file support, validation at startup rather than at first access. |
| Request validation error formatting | try/except in every route | FastAPI `RequestValidationError` exception handler | One handler catches all Pydantic validation failures across all routes. |
| ASGI test client | `subprocess` + `requests` | `httpx.AsyncClient(app=app)` | In-process — no port binding, no network, full async support including streaming. |

**Key insight:** FastAPI's contract — Pydantic models in, Pydantic models out, automatic OpenAPI generation — eliminates the most tedious parts of API development. The planner should focus tasks on what FastAPI does NOT do: the SSE generator logic and the `AgentRuntime.astream()` bridge.

---

## Common Pitfalls

### Pitfall 1: astream_events() event name matching

**What goes wrong:** `reason_node` events may have different names depending on how the graph was compiled. If the graph has nested chains or subgraphs, the `event["name"]` may be prefixed (e.g., `"reason_node:reason_node"`).

**Why it happens:** LangGraph 1.x includes the full chain path in event names for nested graphs. The flat `StateGraph` in this project should not have nesting, but it is worth confirming.

**How to avoid:** In `astream_events()`, filter on `event["name"] == "reason_node"` AND `event["event"] == "on_chain_end"`. Add a debug log during Wave 0 development that prints all event names received, then tighten the filter once the actual names are confirmed.

**Warning signs:** `astream()` yields no `StepLog` objects despite the agent running — the event filter is not matching.

### Pitfall 2: done event answer is empty

**What goes wrong:** The `done` event needs the final answer string, but `astream_events()` only provides intermediate states. Assembling the final answer requires either reading the last `StepLog.reasoning` or issuing a second `ainvoke()` call.

**Why it happens:** `astream_events()` does not naturally emit the 3-tuple `(answer, logs, session_id)` that `arun()` returns.

**How to avoid:** Recommended implementation — `astream()` accumulates logs internally. At generator exhaustion, emit the `done` sentinel carrying `(last_step_log.reasoning, session_id, total_steps)`. Alternatively, run `arun()` first, cache the result, then replay logs as a generator. The replay approach is simpler but not true streaming (the entire run completes before any SSE event is sent). The `astream_events()` approach is true streaming but requires careful final-answer extraction.

**Decision guidance for Claude's Discretion:** Use the `astream_events()` approach with accumulated `StepLog` list and yield the final `done` event at generator exhaustion using the last non-tool-calling step's reasoning.

### Pitfall 3: datetime serialization in JSON

**What goes wrong:** `json.dumps(dataclasses.asdict(step_log))` raises `TypeError: Object of type datetime is not JSON serializable` because `StepLog.timestamp` is a `datetime` object.

**Why it happens:** Python's `json.dumps` does not handle `datetime` by default.

**How to avoid:** Either (a) use a Pydantic `StepLogSchema(BaseModel)` wrapper that inherits automatic datetime serialization via `model_dump(mode='json')`, or (b) call `step_log.timestamp.isoformat()` explicitly when building the SSE payload dict.

**Recommendation:** Option (b) is simpler — the payload dict in the route is already explicit. No need for an intermediate Pydantic model just for serialization.

### Pitfall 4: AgentFactory.build() requires a YAML file path, not a definition object

**What goes wrong:** `AgentFactory.build()` takes a file path (`str`) and reads the YAML file. In the chat route, the definition is already in the registry — calling `AgentFactory.build(definition)` will fail because `definition` is not a path string.

**Why it happens:** Phase 5 `AgentFactory.build()` is a file-path factory. Phase 6 needs a `build_from_definition()` variant that accepts an already-loaded `AgentDefinition`.

**How to avoid:** Add `AgentFactory.build_from_definition(definition, llm=None, checkpointer=None) -> AgentRuntime` as a new static method. This is a one-method addition to the factory module, does not change the existing `build()` signature, and is backward compatible.

### Pitfall 5: Per-request AgentRuntime construction is expensive

**What goes wrong:** Creating a new `AgentRuntime` on every chat request compiles the LangGraph `StateGraph` on every call. Graph compilation is not free — it validates edges, wraps nodes, and calls `llm.bind_tools()`.

**Why it happens:** The current `AgentRuntime.__init__` always calls `build_graph()` which calls `graph.compile()`.

**How to avoid:** Cache compiled runtimes in a `dict[agent_id, AgentRuntime]` held in the FastAPI app state (`app.state.runtimes`). Build the runtime once at startup (during `lifespan`) and reuse it per request. If the agent is dynamically registered via `POST /agents`, build and cache at registration time.

**v1 scope note:** Since `session_id` and `checkpointer` are per-request, the `AgentRuntime` must be instantiated with the checkpointer, but the `_graph` (compiled graph) can be shared. This is safe because LangGraph compiled graphs are stateless — state lives in the checkpointer, not the graph object.

### Pitfall 6: registry.get() raises KeyError, not HTTPException

**What goes wrong:** `registry.get(agent_id)` raises `KeyError` when the agent is not found. If this propagates unhandled in a FastAPI route, it becomes a 500 Internal Server Error instead of 404.

**How to avoid:** Wrap every `registry.get()` call in try/except and raise `HTTPException(status_code=404, detail={"error": {...}})` with the D-15 error structure.

### Pitfall 7: `POST /agents` YAML content is a string, not a file

**What goes wrong:** `AgentDefinition.from_yaml()` expects a file path. The `POST /agents` endpoint receives YAML as a string in `{"yaml_content": "..."}`. Calling `from_yaml(yaml_content)` will fail because the string is not a path.

**How to avoid:** Write the YAML string to a `tempfile.NamedTemporaryFile` and call `from_yaml(temp_path)`, OR add a `AgentDefinition.from_yaml_string(yaml_str)` classmethod that parses the string directly with `yaml.safe_load()` and passes to `cls.model_validate()`. The classmethod approach is cleaner and avoids temp file cleanup.

---

## Code Examples

Verified patterns from official sources and codebase inspection:

### Pydantic Request/Response Schemas

```python
# Source: 06-CONTEXT.md D-07, D-10, D-15 + Pydantic v2 pattern
from __future__ import annotations
from typing import Optional
from pydantic import BaseModel, ConfigDict


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str
    session_id: Optional[str] = None


class RegisterAgentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    yaml_content: str


class AgentSummary(BaseModel):
    """Minimal agent info for GET /agents list."""
    agent_id: str
    name: str
    model: str
    tool_count: int
    memory_strategy: str


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: Optional[object] = None


class ErrorResponse(BaseModel):
    error: ErrorDetail
```

### GET /agents — list all

```python
# Source: AgentRegistry.list_all() returns list[AgentDefinition]
@router.get("/", response_model=list[AgentSummary])
async def list_agents():
    definitions = registry.list_all()
    return [
        AgentSummary(
            agent_id=d.agent_id,
            name=d.name,
            model=d.model,
            tool_count=len(d.tools),
            memory_strategy=d.memory.strategy,
        )
        for d in definitions
    ]
```

### DELETE /agents/{agent_id}

```python
# Source: AgentRegistry.unregister() is a no-op if not found — D-12 requires 404 for missing
@router.delete("/{agent_id}", status_code=204)
async def delete_agent(agent_id: str):
    try:
        registry.get(agent_id)   # raises KeyError if not found
    except KeyError:
        raise HTTPException(
            status_code=404,
            detail={"error": {"code": "agent_not_found",
                               "message": f"Agent '{agent_id}' not registered",
                               "details": None}},
        )
    registry.unregister(agent_id)
```

### POST /agents — dynamic registration

```python
# Source: D-10, D-11, D-12 + AgentDefinition.from_yaml() pattern
import tempfile, os

@router.post("/", status_code=201)
async def register_agent(req: RegisterAgentRequest):
    # Check for duplicate first (D-12)
    try:
        import yaml
        raw = yaml.safe_load(req.yaml_content) or {}
        candidate_id = raw.get("agent_id", "")
    except Exception:
        raise HTTPException(status_code=422,
            detail={"error": {"code": "invalid_yaml",
                               "message": "YAML content is not valid", "details": None}})

    if candidate_id and candidate_id in [d.agent_id for d in registry.list_all()]:
        raise HTTPException(status_code=409,
            detail={"error": {"code": "agent_already_exists",
                               "message": f"Agent '{candidate_id}' already registered",
                               "details": None}})

    # Write to temp file and use existing from_yaml() path (validates schema)
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml",
                                     delete=False, encoding="utf-8") as f:
        f.write(req.yaml_content)
        tmp_path = f.name
    try:
        definition = registry.register(tmp_path)
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=422,
            detail={"error": {"code": "invalid_yaml",
                               "message": str(exc), "details": None}})
    finally:
        os.unlink(tmp_path)

    return definition
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `@app.on_event("startup")` | `@asynccontextmanager lifespan` | FastAPI 0.93 | Old pattern still works but emits DeprecationWarning — use lifespan everywhere |
| `from starlette.testclient import TestClient` | `httpx.AsyncClient(app=app)` | FastAPI 0.95+ | TestClient cannot handle async SSE streams; AsyncClient is required |
| `astream_events(version="v1")` | `astream_events(version="v2")` | LangGraph 1.x | v2 event schema is more consistent; v1 is deprecated |

**Deprecated/outdated:**
- `@app.on_event("startup")` / `@app.on_event("shutdown")`: Replaced by `lifespan`. Still works but will be removed in a future FastAPI version.
- `sse-starlette` as a required package: Raw `StreamingResponse` with `text/event-stream` is sufficient for v1. `sse-starlette` adds `EventSourceResponse` convenience but is not needed.

---

## Open Questions

1. **astream_events() event name for reason_node**
   - What we know: LangGraph emits `on_chain_end` for node completions. The event `name` field should be `"reason_node"` for the flat StateGraph used in this project.
   - What's unclear: Whether LangGraph 1.x prefixes event names with the graph name or nesting path.
   - Recommendation: Add a debug test in Wave 0 that prints all event names to confirm, then tighten the filter.

2. **AgentFactory.build_from_definition() — does it exist?**
   - What we know: `AgentFactory.build()` takes a file path. The chat route has a `AgentDefinition` from the registry.
   - What's unclear: Whether the factory has or needs a `build_from_definition()` method.
   - Recommendation: Add `AgentFactory.build_from_definition(definition, llm=None, checkpointer=None)` as a new static method in Phase 6 Wave 0. This is a ~5-line addition.

3. **done event answer source in astream()**
   - What we know: D-04 requires the `done` event to carry `answer`. `astream_events()` does not naturally emit this.
   - What's unclear: Whether to derive `answer` from the last `StepLog.reasoning` field or from the final AgentState messages.
   - Recommendation: Use `StepLog.reasoning` of the last step where `tool_name` is `None` (final answer step). This avoids a second `ainvoke()` and is consistent with `_extract_final_answer()` logic in `AgentRuntime`.

---

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Python 3.11 | Runtime | ✓ | 3.11.15 | — |
| uv | Package management | ✓ | (confirmed in use) | — |
| pydantic | FastAPI core | ✓ | 2.12.5 (in lock) | — |
| httpx | Test client | ✓ | 0.28.1 (in lock, transitive) | — |
| anyio | httpx streaming | ✓ | 4.13.0 (in lock) | — |
| fastapi | API layer | ✗ | — | Must install (no fallback) |
| uvicorn | ASGI server | ✗ | — | Must install (no fallback) |
| pydantic-settings | Env config | ✗ | — | Must install (`os.environ.get()` fallback for v1 if blocked, but prefer installing) |
| python-multipart | FastAPI forms | ✗ | — | Skip if no file/form uploads; install proactively |

**Missing dependencies with no fallback:**
- `fastapi` — required for all endpoints
- `uvicorn[standard]` — required to run the server

**Missing dependencies with fallback:**
- `pydantic-settings` — can fall back to raw `os.environ.get()` but BaseSettings is strongly preferred
- `python-multipart` — only strictly required if using `Form(...)` parameters; current design uses JSON bodies only

---

## Validation Architecture

### Test Framework

| Property | Value |
|----------|-------|
| Framework | pytest 9.0.2 + pytest-asyncio 1.3.0 |
| Config file | `eeagentforge/pyproject.toml` (`[tool.pytest.ini_options]`, `asyncio_mode = "auto"`) |
| Quick run command | `cd eeagentforge && uv run pytest tests/api/ -x -q` |
| Full suite command | `cd eeagentforge && uv run pytest tests/ -q` |

### Phase Requirements to Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| API-01 | POST /agents/{id}/chat returns response | integration | `uv run pytest tests/api/test_agents.py::test_chat_returns_response -x` | ❌ Wave 0 |
| API-02 | GET /agents returns agent list | integration | `uv run pytest tests/api/test_agents.py::test_list_agents -x` | ❌ Wave 0 |
| API-03 | POST /agents registers new agent without restart | integration | `uv run pytest tests/api/test_agents.py::test_register_agent -x` | ❌ Wave 0 |
| API-04 | Chat endpoint streams SSE events to curl | integration | `uv run pytest tests/api/test_agents.py::test_chat_sse_streams -x` | ❌ Wave 0 |
| API-05 | /docs returns 200 with OpenAPI HTML | smoke | `uv run pytest tests/api/test_agents.py::test_docs_available -x` | ❌ Wave 0 |

All 5 API requirements map to automated tests. No manual-only test cases.

### Sampling Rate

- **Per task commit:** `cd eeagentforge && uv run pytest tests/api/ -x -q`
- **Per wave merge:** `cd eeagentforge && uv run pytest tests/ -q`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps

- [ ] `eeagentforge/tests/api/__init__.py` — marks test package
- [ ] `eeagentforge/tests/api/conftest.py` — `app` fixture (lifespan override), `async_client` fixture, `stub_runtime` fixture (mocks `AgentRuntime.astream()`)
- [ ] `eeagentforge/tests/api/test_agents.py` — all 5 API endpoint tests in RED state
- [ ] `eeagentforge/eeagentforge/api/__init__.py` — marks API package
- [ ] `eeagentforge/eeagentforge/api/schemas.py` — Pydantic request/response models
- [ ] `eeagentforge/eeagentforge/api/routers/__init__.py` — marks routers package
- [ ] `eeagentforge/eeagentforge/api/routers/agents.py` — 6 route handlers
- [ ] `eeagentforge/eeagentforge/api/main.py` — FastAPI app with lifespan and middleware
- [ ] `eeagentforge/eeagentforge/api/settings.py` — pydantic-settings `Settings` class

---

## Project Constraints (from CLAUDE.md)

| Directive | Category | Applies to Phase 6 |
|-----------|----------|--------------------|
| Python + LangGraph + mem0 + FastAPI + Web UI stack — decided, immutable | Stack constraint | Yes — FastAPI is the mandated API framework |
| LLM decoupled via YAML config, no hardcoded models | Core design | Yes — chat routes must not hardcode any model |
| Config-driven: all agent characteristics via YAML | Design constraint | Yes — `POST /agents` accepts YAML, never Python code |
| No hardcoded secrets — always environment variables | Security | Yes — `ANTHROPIC_API_KEY`, `OPENAI_API_KEY` from env via pydantic-settings |
| OWASP Top 10: no hardcoded secrets, input validated | Security | Yes — validate YAML input before registry.register() |
| TDD mandate: RED-GREEN-REFACTOR, 80%+ coverage | Testing | Yes — write failing tests first for all 5 API requirements |
| Pydantic v2 `BaseModel` + `ConfigDict(extra='forbid')` | Established pattern | Yes — use `extra='forbid'` on all request schemas |
| `yaml.safe_load()` always, never `yaml.load()` | Security | Yes — `POST /agents` YAML parsing must use safe_load |
| Functions < 50 lines, files < 800 lines | Code quality | Yes — split routes into `routers/agents.py`, keep `main.py` thin |
| pytest-asyncio `asyncio_mode = "auto"` already set | Testing config | Yes — no need to add `@pytest.mark.asyncio` to async tests |
| `uv` for package management | Tooling | Yes — use `uv add` not `pip install` |

---

## Sources

### Primary (HIGH confidence)
- `eeagentforge/eeagentforge/runtime/agent.py` — `AgentRuntime.arun()` signature and return type confirmed
- `eeagentforge/eeagentforge/runtime/state.py` — `StepLog` dataclass fields confirmed (8 fields)
- `eeagentforge/eeagentforge/factory/agent_registry.py` — `AgentRegistry` API confirmed: `register()`, `scan_dir()`, `get()`, `list_all()`, `unregister()`
- `eeagentforge/eeagentforge/factory/__init__.py` — Public exports confirmed
- `eeagentforge/eeagentforge/factory/checkpointer.py` — `get_checkpointer()` signature confirmed
- `eeagentforge/pyproject.toml` — Existing dependencies confirmed (no fastapi/uvicorn yet)
- `eeagentforge/uv.lock` — `httpx` 0.28.1, `anyio` 4.13.0, `pydantic` 2.12.5 confirmed in lock
- `.planning/phases/06-fastapi-api-streaming/06-CONTEXT.md` — All locked decisions (D-01 through D-16) confirmed
- `CLAUDE.md §Technology Stack` — fastapi ^0.135.2, uvicorn ^0.42.0, pydantic-settings ^2.11.0, python-multipart ^0.0.20 as project-mandated versions

### Secondary (MEDIUM confidence)
- FastAPI lifespan `asynccontextmanager` pattern — training data (FastAPI 0.93+ documented pattern; confirmed by CONTEXT.md D-13 which references this pattern explicitly)
- `httpx.AsyncClient(app=app)` ASGI transport for SSE test — training data (well-established pattern; FastAPI official testing docs reference this)
- `graph.astream_events(version="v2")` event schema — training data for LangGraph 1.x (graph.py comment mentions `.astream_events()` as a supported API)
- `pydantic-settings` 2.13.1 — PyPI response (network available for this package only during research)

### Tertiary (LOW confidence)
- Exact LangGraph `astream_events()` event names for `reason_node` (`on_chain_end` / `name == "reason_node"`) — training data only; must verify with debug test in Wave 0

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all versions from pyproject.toml/uv.lock/CLAUDE.md; fastapi/uvicorn versions from CLAUDE.md project-specific stack doc
- Architecture: HIGH — derived directly from CONTEXT.md locked decisions and existing codebase code inspection
- Pitfalls: HIGH for serialization/registry/factory issues (code-derived); MEDIUM for astream_events() event names (training data)
- SSE patterns: MEDIUM — training data cross-confirmed with FastAPI docs structure and CONTEXT.md design decisions

**Research date:** 2026-04-02
**Valid until:** 2026-05-02 (30 days — FastAPI 0.13x is stable, LangGraph 1.x is stable)
