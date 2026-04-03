# Phase 5: Agent Factory + Session Manager - Research

**Researched:** 2026-04-02
**Domain:** LangGraph checkpointing, Python factory pattern, singleton registry
**Confidence:** HIGH

---

## Summary

Phase 5 extracts `AgentFactory` and `AgentRegistry` abstractions from the proven `AgentRuntime` (Phases 3-4) and wires in `AsyncSqliteSaver` for cross-session state persistence. The work is primarily structural integration — no new technology surfaces are introduced. All three locked decisions (factory API shape, session_id ownership, registry design) map cleanly onto existing code and verified LangGraph 1.1.4 behavior.

The `langgraph-checkpoint-sqlite` package is already declared in `pyproject.toml` and installed at version `3.0.3` (satisfying the `>=2.0.11` constraint). The import path is `from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver` — NOT `import langgraph_checkpoint_sqlite` (that top-level module does not exist in 3.0.3). The `AsyncSqliteSaver` requires `aiosqlite` as a peer dep; it is already present in the venv. The singleton checkpointer pattern (single `aiosqlite.Connection` shared across all `AgentRuntime` instances) is verified to work correctly with thread isolation by `thread_id`.

The 61 existing tests all pass and provide the baseline regression floor for Phase 5 additions.

**Primary recommendation:** Implement in two clean waves — Wave 1: checkpointer infrastructure + `AgentRuntime` extension; Wave 2: `AgentFactory` and `AgentRegistry` modules + end-to-end tests.

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

**Factory API Shape**
- D-01: `AgentFactory.build(yaml_path: str) -> AgentRuntime` — static method, full YAML path, returns `AgentRuntime` instance (no new wrapper type).
- D-02: Every `build()` call creates a new `AgentRuntime`. No caching. Caller (Phase 6) owns lifecycle.
- D-03: YAML load failure (path missing / schema invalid) raises `ValueError` or `ValidationError`, never returns `None`.
- D-04: `AgentFactory.build()` is a static method — no instantiation needed: `runtime = AgentFactory.build("agents/echo.yaml")`.

**Session ID Ownership**
- D-05: `AgentRuntime.arun()` gains `session_id: str | None = None` parameter. When `None`, a UUID4 is auto-generated, making the call a fresh session.
- D-06: `arun()` return type extends to `(answer: str, logs: list[StepLog], session_id: str)` — the three-tuple. Phase 6 returns `session_id` in API responses.
- D-07: `session_id` IS the LangGraph `thread_id`. `arun()` passes `session_id` as `config["configurable"]["thread_id"]`. Same `session_id` on a second `arun()` call continues the conversation.

**Registry Initialization**
- D-08: `AgentRegistry` is a global singleton with these methods:
  - `register(yaml_path: str)` — explicit single-agent registration
  - `scan_dir(agents_dir: str)` — bulk register all `.yaml` in a directory (loops over `register()`)
  - `get(agent_id: str) -> AgentDefinition`
  - `list_all() -> list[AgentDefinition]`
  - `unregister(agent_id: str)` — for Phase 6 `DELETE /agents/{id}`
- D-09: Registry stores only `AgentDefinition` — no `AgentRuntime` instances. Factory creates runtime on demand.
- D-10: `list_all()` returns `list[AgentDefinition]`. No new `AgentSummary` type.

**Checkpointer Storage**
- D-11: SQLite file at `.checkpoints/agents.db` by default; overridable via `CHECKPOINTS_DB_PATH` env var.
- D-12: LangGraph isolates sessions by `thread_id` — all agents and sessions share one DB file safely.
- D-13: Checkpointer lifecycle: Claude's discretion (see below).

### Claude's Discretion

- `AsyncSqliteSaver` lifecycle: `async with` context manager vs global singleton
- How `AgentRuntime.__init__()` accepts optional `checkpointer` parameter (for test injection)
- Auto-creation logic for `.checkpoints/` directory when it does not exist
- `session_id` auto-generation implementation (`uuid.uuid4()` vs other)

### Deferred Ideas (OUT OF SCOPE)

- `top_k` YAML configurability (`AgentDefinition.memory.top_k`) — Phase 6+
- `AgentRegistry.watch_dir()` filesystem hot reload — v2+
- `SessionManager` standalone class — v1 does not need it
- Per-agent SQLite DB files — v2 multi-tenant only
</user_constraints>

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| CONFIG-01 | Developer can define Agent via YAML (persona, model, tools, memory strategy) | `AgentFactory.build(yaml_path)` calls `AgentDefinition.from_yaml()` — already verified in Phases 1-4. Factory is the end-to-end integration layer. |
| CONFIG-02 | System validates YAML at load time, invalid config yields clear error (not crash) | D-03 locks this: `build()` raises `ValueError` / `ValidationError` on bad YAML, forwarding the human-readable error from `from_yaml()`. |
| RUNTIME-01 | Agent executes ReAct loop (reason → tool call → observe → reason) | Factory-built runtime inherits the full LangGraph ReAct graph from Phase 3. End-to-end factory test exercises this path with real YAML files (`echo_agent.yaml`, `calculator_agent.yaml`). |
</phase_requirements>

---

## Standard Stack

### Core (Already in pyproject.toml)

| Library | Installed Version | Purpose | Import Path |
|---------|-------------------|---------|-------------|
| `langgraph` | 1.1.4 | StateGraph + compiled graph with checkpointer | `from langgraph.graph import StateGraph, END, START` |
| `langgraph-checkpoint-sqlite` | 3.0.3 | `AsyncSqliteSaver` for session persistence | `from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver` |
| `aiosqlite` | (transitive dep) | Async SQLite driver used by `AsyncSqliteSaver` | `import aiosqlite` |
| `langgraph.checkpoint.memory` | (bundled) | `MemorySaver` — in-memory test double | `from langgraph.checkpoint.memory import MemorySaver` |

### No New Dependencies Required

Phase 5 adds zero new packages to `pyproject.toml`. All required libraries are already installed.

**Verification command:**
```bash
ls .venv/lib/python3.11/site-packages/ | grep -i checkpoint
# langgraph_checkpoint-4.0.1.dist-info
# langgraph_checkpoint_sqlite-3.0.3.dist-info
```

---

## Architecture Patterns

### Recommended Project Structure (New Module)

```
eeagentforge/
├── factory/
│   ├── __init__.py          # exports: AgentFactory, AgentRegistry, registry
│   ├── factory.py           # AgentFactory.build() static method
│   └── agent_registry.py   # AgentRegistry singleton class + registry module var
├── runtime/
│   ├── agent.py             # AgentRuntime — extended with checkpointer + session_id
│   └── graph.py             # build_graph() — extended with checkpointer= param
└── ...
```

This mirrors the existing `eeagentforge/tools/__init__.py` pattern where `from eeagentforge.tools import registry` gives the module-level singleton.

### Pattern 1: AgentRuntime Checkpointer Injection

**What:** `AgentRuntime.__init__()` accepts an optional `checkpointer` parameter. When `None`, the runtime operates without persistence (backward-compatible). When set, the graph is compiled with it.

**Why:** Follows the established dependency-injection pattern from Phases 2-3 (`llm=None`, `registry=None`). Tests inject `MemorySaver()` instead of `AsyncSqliteSaver` — no file system or async setup required in test bodies.

**Verified API:**
```python
# Source: verified against installed langgraph 1.1.4
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
import aiosqlite

# Direct constructor — singleton-friendly (verified working)
conn = await aiosqlite.connect(".checkpoints/agents.db")
saver = AsyncSqliteSaver(conn)
await saver.setup()  # creates tables if not exists (idempotent)

# Compile graph WITH checkpointer
compiled = graph.compile(checkpointer=saver)
```

**graph.py change** (minimal surgical edit):
```python
def build_graph(llm, tools, definition, checkpointer=None):
    # ... existing node setup ...
    return graph.compile(checkpointer=checkpointer)
    # When checkpointer=None, behavior is identical to current Phase 3
```

### Pattern 2: session_id as thread_id

**What:** `arun()` receives `session_id: str | None = None`. If `None`, generates `str(uuid.uuid4())`. Passes it as `config["configurable"]["thread_id"]`.

**Critical finding (verified):** When a checkpointer IS attached to the graph, `thread_id` is MANDATORY. LangGraph raises:
```
ValueError: Checkpointer requires one or more of the following 'configurable' keys: thread_id, checkpoint_ns, checkpoint_id
```
Therefore `arun()` must ALWAYS ensure `session_id` is non-empty before calling `ainvoke()`.

**Verified config shape:**
```python
# Source: verified against langgraph 1.1.4
config = {
    "recursion_limit": self._definition.max_steps * 3,
    "configurable": {"thread_id": session_id},
}
result = await self._graph.ainvoke(initial_state, config=config)
```

**Return type extension:**
```python
async def arun(
    self,
    messages: list[BaseMessage],
    output_schema: Any = None,
    session_id: str | None = None,
) -> tuple[str, list[StepLog], str]:
    if session_id is None:
        session_id = str(uuid.uuid4())
    # ... existing logic ...
    return final_answer, logs, session_id
```

**Backward compatibility note:** All 4 existing `test_agent.py` tests call `arun()` with two positional args and unpack a 2-tuple. They will break when the return type becomes a 3-tuple. The test file must be updated to unpack `answer, logs, session_id = await runtime.arun(...)` or use `answer, logs, _ = ...`.

### Pattern 3: AgentFactory Static Method

**What:** Thin facade over the already-proven `AgentDefinition.from_yaml()` + `AgentRuntime()` construction path.

```python
# Source: follows established pattern from config/loader.py
class AgentFactory:
    @staticmethod
    def build(
        yaml_path: str,
        llm=None,          # test injection point (D-04 discretion)
        checkpointer=None, # test injection point (D-04 discretion)
    ) -> AgentRuntime:
        # ValueError/ValidationError from from_yaml() propagates naturally (D-03)
        definition = AgentDefinition.from_yaml(yaml_path)
        return AgentRuntime(
            definition=definition,
            llm=llm,
            checkpointer=checkpointer,
        )
```

No caching logic needed (D-02 — caller owns lifecycle).

### Pattern 4: AgentRegistry Singleton

**What:** Module-level singleton using the identical pattern as `eeagentforge/tools/__init__.py`.

```python
# eeagentforge/factory/agent_registry.py
class AgentRegistry:
    def __init__(self) -> None:
        self._agents: dict[str, AgentDefinition] = {}

    def register(self, yaml_path: str) -> AgentDefinition:
        definition = AgentDefinition.from_yaml(yaml_path)
        self._agents[definition.agent_id] = definition
        return definition

    def scan_dir(self, agents_dir: str) -> list[AgentDefinition]:
        import glob
        paths = glob.glob(str(Path(agents_dir) / "*.yaml"))
        return [self.register(p) for p in sorted(paths)]

    def get(self, agent_id: str) -> AgentDefinition:
        if agent_id not in self._agents:
            raise KeyError(f"Agent '{agent_id}' not registered")
        return self._agents[agent_id]

    def list_all(self) -> list[AgentDefinition]:
        return list(self._agents.values())

    def unregister(self, agent_id: str) -> None:
        self._agents.pop(agent_id, None)

# Module-level singleton — same pattern as eeagentforge/tools/__init__.py
registry = AgentRegistry()
```

### Pattern 5: AsyncSqliteSaver Lifecycle (Recommended: Global Singleton)

**Decision rationale (Claude's Discretion):**

`from_conn_string()` is an `@asynccontextmanager` — it cannot be held open across multiple unrelated `arun()` calls (it closes the connection when the context exits). For a server process (Phase 6+), the connection must outlive individual requests.

**Recommended pattern — lazy global singleton:**

```python
# eeagentforge/factory/checkpointer.py
import asyncio
import os
from pathlib import Path

_saver = None
_conn = None

async def get_checkpointer():
    global _saver, _conn
    if _saver is not None:
        return _saver
    import aiosqlite
    from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
    db_path = os.environ.get("CHECKPOINTS_DB_PATH", ".checkpoints/agents.db")
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)  # auto-create dir
    _conn = await aiosqlite.connect(db_path)
    _saver = AsyncSqliteSaver(_conn)
    await _saver.setup()
    return _saver
```

**Test injection:** Tests pass `MemorySaver()` directly to `AgentFactory.build(checkpointer=MemorySaver())` — `get_checkpointer()` is never called in tests.

### Anti-Patterns to Avoid

- **Using `from_conn_string()` as a per-call context manager:** Opens and closes a DB connection per `arun()` call. Works for a single test but breaks for server use (Phase 6).
- **Storing `AgentRuntime` in `AgentRegistry`:** D-09 explicitly forbids this. Registry is a config store, not a runtime store.
- **Calling `setup()` every time:** `AsyncSqliteSaver.setup()` is idempotent but acquires an async lock each call. Call once at initialization.
- **Modifying `AgentDefinition.schema` in Phase 5:** D in CONTEXT.md states `AgentDefinition` schema is frozen. No changes to `models.py`.
- **Passing `None` as `thread_id` to a graph compiled with a checkpointer:** Raises `ValueError` from LangGraph. `arun()` must guarantee a non-None UUID before calling `ainvoke()`.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Session state storage | Custom SQLite session table | `AsyncSqliteSaver` + `thread_id` | LangGraph manages schema, WAL mode, locking, and checkpoint serialization. Rolling custom breaks checkpoint resume. |
| Session ID uniqueness | Custom ID generator | `str(uuid.uuid4())` | UUID4 is cryptographically random with 2^122 unique values. No coordination, no registry. |
| In-memory test checkpointer | Mock/fake checkpointer | `MemorySaver()` from `langgraph.checkpoint.memory` | `MemorySaver` is a first-class LangGraph checkpointer implementing the full `BaseCheckpointSaver` contract. It works identically to `AsyncSqliteSaver` in tests — verified. |
| Directory creation | `if not os.path.exists(): os.mkdir()` | `Path(db_path).parent.mkdir(parents=True, exist_ok=True)` | Thread-safe, handles nested paths, no-ops if already exists. |

**Key insight:** LangGraph's `thread_id` mechanism provides session isolation for free. The only Phase 5 code needed is the plumbing that passes `session_id` into `config["configurable"]["thread_id"]`.

---

## Common Pitfalls

### Pitfall 1: Thread_id Required When Checkpointer Is Attached

**What goes wrong:** Code compiles graph with checkpointer, then calls `ainvoke()` without `config["configurable"]["thread_id"]`. LangGraph raises `ValueError: Checkpointer requires one or more of the following 'configurable' keys: thread_id`.

**Why it happens:** The checkpointer requires a stable key to read/write state. Without `thread_id`, it cannot determine which checkpoint to load.

**How to avoid:** `arun()` must generate `session_id = str(uuid.uuid4())` before the `ainvoke()` call when `session_id` parameter is `None`. The config must always include `"configurable": {"thread_id": session_id}`.

**Warning signs:** `ValueError` mentioning `configurable` keys in test or runtime output.

### Pitfall 2: Existing 2-Tuple arun() Callers Break

**What goes wrong:** All 4 tests in `test_agent.py` unpack `answer, logs = await runtime.arun(...)`. When `arun()` returns a 3-tuple, `ValueError: too many values to unpack` is raised.

**Why it happens:** Python tuple unpacking is strict. A 3-tuple cannot be unpacked into 2 variables.

**How to avoid:** Update `test_agent.py` to unpack 3 values: `answer, logs, session_id = await runtime.arun(...)`. Also update any doc examples (echo_agent.yaml comment).

**Warning signs:** `ValueError: too many values to unpack (expected 2)` in test output.

### Pitfall 3: `from_conn_string` Closes Connection After Context

**What goes wrong:** Using `async with AsyncSqliteSaver.from_conn_string(path) as saver:` as the lifecycle pattern. The connection closes when the `async with` block exits, making `saver` unusable outside it.

**Why it happens:** `from_conn_string` is decorated with `@asynccontextmanager`. It wraps `aiosqlite.connect()` which closes on exit.

**How to avoid:** Use the direct constructor: `conn = await aiosqlite.connect(path); saver = AsyncSqliteSaver(conn)`. Manage `conn` lifetime explicitly. Use `get_checkpointer()` lazy singleton.

**Warning signs:** `aiosqlite.ProgrammingError: Cannot operate on a closed database` on second `arun()` call.

### Pitfall 4: AgentRegistry Test State Bleed

**What goes wrong:** Tests share the module-level `registry` singleton. One test registers an agent; the next test starts with it already present, causing false positives or ID collisions.

**Why it happens:** Module-level singletons persist across tests in the same pytest session.

**How to avoid:** Each test that exercises `AgentRegistry` should instantiate a fresh `AgentRegistry()` directly — same pattern as `fresh_registry` in `tests/tools/conftest.py`. Do NOT import and mutate the module-level `registry` singleton in tests.

**Warning signs:** Test order-dependent failures; `KeyError` on `unregister()` of an agent that was never registered in that test.

### Pitfall 5: setup() Not Called Before First Use

**What goes wrong:** `AsyncSqliteSaver` created via direct constructor but `setup()` not called before graph compilation and `ainvoke()`. First call raises `OperationalError: no such table: checkpoints`.

**Why it happens:** `setup()` creates the `checkpoints` and `writes` tables. Unlike `from_conn_string()`, the direct constructor does not auto-call `setup()`.

**How to avoid:** Call `await saver.setup()` immediately after `AsyncSqliteSaver(conn)` construction. In the singleton factory, call once during initialization.

**Warning signs:** `sqlite3.OperationalError: no such table: checkpoints` on first `ainvoke()` with checkpointer.

---

## Code Examples

Verified patterns from direct inspection of installed langgraph 1.1.4 + aiosqlite:

### AsyncSqliteSaver Constructor (Verified)
```python
# Source: inspected AsyncSqliteSaver.__init__ on langgraph-checkpoint-sqlite 3.0.3
import aiosqlite
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

# Correct import path (NOT `import langgraph_checkpoint_sqlite` — that module doesn't exist)
conn = await aiosqlite.connect(".checkpoints/agents.db")
saver = AsyncSqliteSaver(conn)
await saver.setup()  # creates tables; idempotent
```

### graph.compile() with Checkpointer (Verified)
```python
# Source: inspected graph.compile() signature in langgraph 1.1.4
# compile(checkpointer: Checkpointer = None, *, cache=None, store=None, ...) -> CompiledStateGraph
compiled = graph.compile(checkpointer=saver)  # saver=None → stateless (Phase 3 behavior)
```

### ainvoke with thread_id (Verified)
```python
# Source: verified by running against langgraph 1.1.4 in installed venv
config = {
    "recursion_limit": self._definition.max_steps * 3,
    "configurable": {"thread_id": session_id},  # REQUIRED when checkpointer attached
}
result = await self._graph.ainvoke(initial_state, config=config)
```

### MemorySaver as Test Double (Verified)
```python
# Source: verified MemorySaver passes same tests as AsyncSqliteSaver
from langgraph.checkpoint.memory import MemorySaver

# MemorySaver() is in langgraph.checkpoint.memory.InMemorySaver (aliased)
# No async setup needed — just instantiate
saver = MemorySaver()
runtime = AgentRuntime(definition=make_definition(), llm=stub_llm, checkpointer=saver)
answer, logs, session_id = await runtime.arun([HumanMessage(content="hi")])
```

### Session Continuation Pattern (Verified)
```python
# Source: verified by running against langgraph 1.1.4 in installed venv
# First turn
answer1, logs1, sid = await runtime.arun([HumanMessage(content="My name is Alice")])
# Second turn — same session continues via same session_id
answer2, logs2, _ = await runtime.arun(
    [HumanMessage(content="What's my name?")],
    session_id=sid,  # LangGraph loads prior checkpoint for thread_id=sid
)
# answer2 should contain "Alice" (from checkpointed history)
```

### AgentFactory.build() Pattern
```python
# Thin facade — follows config/loader.py style
from eeagentforge.factory import AgentFactory

# Production use
runtime = AgentFactory.build("agents/echo_agent.yaml")

# Test use — inject stubs to avoid API calls
runtime = AgentFactory.build("agents/echo_agent.yaml", llm=stub_llm, checkpointer=MemorySaver())
```

---

## State of the Art

| Old Approach | Current Approach | Impact |
|--------------|------------------|--------|
| Phase 3: `graph.compile()` with no checkpointer | Phase 5: `graph.compile(checkpointer=saver)` | Graph gains session memory across `arun()` calls |
| Phase 3: `arun()` returns `(str, list[StepLog])` | Phase 5: `arun()` returns `(str, list[StepLog], str)` | Session ID flows out to callers |
| Phase 3: Direct `AgentRuntime(definition)` construction | Phase 5: `AgentFactory.build(yaml_path)` | Single entry point; Phase 6 never touches `AgentRuntime` directly |
| No agent catalog | `AgentRegistry` singleton | Phase 6 `GET /agents` can list all registered agents |

**Deprecated/outdated in this phase:**
- `answer, logs = await runtime.arun(...)` — becomes `answer, logs, session_id = ...`. All 4 existing test_agent.py tests must be updated.

---

## Open Questions

1. **Phase 4 completion state**
   - What we know: Phase 4 context shows decisions were made (D-01 through D-18), plans were created (04-01 through 04-05), but no `tests/memory/` directory exists yet.
   - What's unclear: Did Phase 4 execute? The `eeagentforge/eeagentforge/` module tree has no `memory/` module. STATE.md shows "Phase 5 context gathered" but Phase 4 plans are only in `.planning/`.
   - Recommendation: Phase 5 planner should note this dependency explicitly. If Phase 4 never ran, `arun()` still accepts `output_schema` as a stub. Phase 5 extensions to `arun()` should be compatible with the Phase 4 signature whether or not Phase 4 ran.

2. **Checkpointer and memory: interaction when both are active**
   - What we know: Phase 4 adds mem0 `search/add` calls inside `reason_node`. Phase 5 adds `AsyncSqliteSaver` for LangGraph state checkpointing. These are independent systems.
   - What's unclear: When `memory.strategy == "persistent"` AND a `session_id` is provided, mem0 stores extracted facts AND LangGraph checkpoints full message state. This is redundant for the message list but correct design (mem0 = semantic facts, LangGraph = raw messages).
   - Recommendation: No code change needed. Document the distinction in code comments.

---

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| `langgraph` | Core graph + checkpointer compile | Yes | 1.1.4 | — |
| `langgraph-checkpoint-sqlite` | `AsyncSqliteSaver` | Yes | 3.0.3 | — |
| `aiosqlite` | `AsyncSqliteSaver` constructor | Yes | (transitive dep) | — |
| `langgraph.checkpoint.memory.MemorySaver` | Test double | Yes | bundled with langgraph | — |
| `uuid` | session_id generation | Yes | stdlib | — |
| `pathlib.Path` | `.checkpoints/` dir creation | Yes | stdlib | — |
| Python 3.11 | Runtime | Yes | 3.11.15 (venv) | — |
| `pytest-asyncio` | Async tests | Yes | declared in dev deps | — |

**Missing dependencies with no fallback:** None.

**Missing dependencies with fallback:** None — all Phase 5 dependencies are available.

---

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest 8.x + pytest-asyncio |
| Config file | `eeagentforge/pyproject.toml` `[tool.pytest.ini_options]` |
| Quick run command | `cd eeagentforge && .venv/bin/python3 -m pytest tests/factory/ -x -q` |
| Full suite command | `cd eeagentforge && .venv/bin/python3 -m pytest tests/ -x -q` |

**Baseline:** 61 tests pass before Phase 5 begins. All must continue to pass after.

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| CONFIG-01 | `AgentFactory.build("agents/echo_agent.yaml")` returns working `AgentRuntime` | integration | `pytest tests/factory/test_factory.py::test_build_echo_agent -x` | No — Wave 0 |
| CONFIG-02 | `AgentFactory.build("nonexistent.yaml")` raises `FileNotFoundError` or `ValueError` | unit | `pytest tests/factory/test_factory.py::test_build_missing_yaml -x` | No — Wave 0 |
| CONFIG-02 | `AgentFactory.build("bad_schema.yaml")` raises `ValueError` with readable message | unit | `pytest tests/factory/test_factory.py::test_build_invalid_schema -x` | No — Wave 0 |
| RUNTIME-01 | `AgentFactory.build(yaml)` + `arun()` with stub LLM returns answer + logs + session_id | integration | `pytest tests/factory/test_factory.py::test_arun_returns_three_tuple -x` | No — Wave 0 |
| D-05/D-06/D-07 | Same `session_id` passed to second `arun()` continues prior conversation | integration | `pytest tests/factory/test_session.py::test_session_continuation -x` | No — Wave 0 |
| D-05 | `arun()` with `session_id=None` auto-generates a UUID4 | unit | `pytest tests/runtime/test_agent.py::test_arun_auto_generates_session_id -x` | No — Wave 0 |
| D-08 | `AgentRegistry.register()` + `get()` + `list_all()` + `unregister()` | unit | `pytest tests/factory/test_registry.py -x` | No — Wave 0 |
| D-08 | `scan_dir()` registers all `.yaml` files in a directory | unit | `pytest tests/factory/test_registry.py::test_scan_dir -x` | No — Wave 0 |
| Regression | All 61 existing tests continue to pass | regression | `pytest tests/ -x -q` | Yes (61 tests) |

### Sampling Rate
- **Per task commit:** `cd eeagentforge && .venv/bin/python3 -m pytest tests/ -x -q`
- **Per wave merge:** `cd eeagentforge && .venv/bin/python3 -m pytest tests/ -q`
- **Phase gate:** Full suite green (no failures, no errors) before `/gsd:verify-work`

### Wave 0 Gaps
- [ ] `tests/factory/__init__.py` — package file for new test directory
- [ ] `tests/factory/test_factory.py` — covers CONFIG-01, CONFIG-02, RUNTIME-01 (factory path)
- [ ] `tests/factory/test_registry.py` — covers D-08 (AgentRegistry full interface)
- [ ] `tests/factory/test_session.py` — covers D-05/D-06/D-07 (session_id continuity)
- [ ] Update `tests/runtime/test_agent.py` — unpack 3-tuple (`answer, logs, session_id = await runtime.arun(...)`) in all 4 existing tests

---

## Sources

### Primary (HIGH confidence)

- Direct inspection of installed `langgraph 1.1.4` + `langgraph-checkpoint-sqlite 3.0.3` via venv Python
  - Verified: `AsyncSqliteSaver.__init__(self, conn, *, serde=None)` signature
  - Verified: `AsyncSqliteSaver.setup()` creates `checkpoints` and `writes` tables with WAL mode
  - Verified: `graph.compile(checkpointer=saver)` accepts `Checkpointer | None`
  - Verified: `ainvoke()` with `config={"configurable": {"thread_id": "..."}}` enables session continuity
  - Verified: Missing `thread_id` raises `ValueError: Checkpointer requires one or more of the following 'configurable' keys`
  - Verified: `MemorySaver()` from `langgraph.checkpoint.memory` implements the full `BaseCheckpointSaver` contract and works as a test double
  - Verified: Direct constructor + `.setup()` is a valid singleton-friendly alternative to `from_conn_string()`
  - Verified: Sessions are isolated by `thread_id` — two sessions using the same `AsyncSqliteSaver` do not share state
- `eeagentforge/eeagentforge/runtime/agent.py` — current `arun()` signature and `config` dict shape
- `eeagentforge/eeagentforge/runtime/graph.py` — current `build_graph()` signature (no checkpointer arg yet)
- `eeagentforge/eeagentforge/config/models.py` — `AgentDefinition` schema (frozen, `agent_id` field confirmed)
- `eeagentforge/pyproject.toml` — `langgraph-checkpoint-sqlite>=2.0.11` already declared; no new dep needed
- `.planning/phases/05-agent-factory-session-manager/05-CONTEXT.md` — all locked decisions

### Secondary (MEDIUM confidence)

- `.planning/phases/04-memory-integration/04-CONTEXT.md` — Phase 4 boundary (checkpointer explicitly deferred to Phase 5)
- `.planning/STATE.md` — accumulated decisions from Phases 1-4 (dependency injection pattern, lazy imports, singleton via module-level var)

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all packages installed and API verified by running code against installed venv
- Architecture patterns: HIGH — all patterns verified by running code, or directly follow established Phase 1-4 conventions
- Pitfalls: HIGH — Pitfalls 1 and 2 verified by observation; 3, 4, 5 follow from API behavior

**Research date:** 2026-04-02
**Valid until:** 2026-05-02 (LangGraph 1.x API stable; checkpoint-sqlite 3.x API stable)
