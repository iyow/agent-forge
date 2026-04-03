# Phase 3: Core Agent Runtime - Research

**Researched:** 2026-04-01
**Domain:** LangGraph 1.x StateGraph, ToolRegistry, ReAct loop execution
**Confidence:** HIGH

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

**Graph Construction**
- D-01: Use hand-rolled `StateGraph` with custom `reason_node` and `tool_node` — NOT `create_react_agent` prebuilt.
- D-02: `reason_node` contains: LLM call, max_steps check, step counter increment, StepLog construction.
- D-03: `tool_node` contains: tool dispatch, exception catching, error-as-observation conversion.
- D-04: Rationale: Phase 4 memory injection is a few lines in `reason_node`; with `create_react_agent` it would require an external message modifier. Custom nodes also make RUNTIME-05 logging straightforward without callbacks.

**Tool Registry Interface**
- D-05: Developer registers tools via function decorator: `@registry.tool(name="web_search", description="...")`
- D-06: Schema is auto-inferred from the function's type annotations (via Pydantic or `inspect`). No separate schema class required for simple tools.
- D-07: `ToolRegistry` maintains a `dict[str, callable]` internally and produces LangChain-compatible `BaseTool` objects for the LangGraph `ToolNode` (or manual dispatch in `tool_node`).
- D-08: `AgentDefinition.tools` whitelist is enforced at graph construction time: only tools whose names appear in the whitelist are bound to that agent's graph. Unrecognized tool names in YAML raise `ValueError` at startup.
- D-09: Tool errors are returned as observation strings, not propagated as exceptions. The `tool_node` wraps every tool call in `try/except` and returns `f"error: {exc}"` as the observation.

**Execution Interface**
- D-10: Runtime is async-first. The single public method is `arun(messages: list) -> tuple[str, list[StepLog]]`.
- D-11: No sync `run()` wrapper is provided. Callers use `asyncio.run(agent.arun(...))` in scripts.
- D-12: Rationale: Phase 6 requires async for SSE streaming; sync-first design introduces thread-lock risks.

**Execution Log (StepLog)**
- D-13: Every ReAct step produces one `StepLog` dataclass with 8 fields: `step: int`, `reasoning: str`, `tool_name: str | None`, `tool_input: dict | None`, `observation: str | None`, `timestamp: datetime`, `token_count: int | None`, `duration_ms: float`.
- D-14: `arun()` returns `(final_answer: str, logs: list[StepLog])`.

**Step Budget (max_steps)**
- D-15: `max_steps` is read from `AgentDefinition.max_steps` (default 25, set in YAML).
- D-16: Enforcement is inside `reason_node`: if `state["steps"] >= max_steps`, the node returns a partial result message instead of calling the LLM again.
- D-17: The partial result message indicates forced termination: `"[max_steps reached] Partial result: ..."`.

**Built-in Tools (TOOLS-02)**
- D-18: Phase 3 ships 2 built-in tools: `echo` (returns input unchanged) and `calculator` (evaluates basic arithmetic using AST, no network calls).
- D-19: Both built-in tools use the decorator API internally, same as user-defined tools.

### Claude's Discretion
- `AgentState` TypedDict field set (beyond `messages` and `steps` — Claude decides what else is needed)
- Whether `ToolRegistry` is a singleton or instantiated per-agent
- Internal LangGraph `MessagesState` vs custom TypedDict for state definition
- Test mock strategy for LangGraph nodes (patch LLM `_generate`, mock tool execution, or both)

### Deferred Ideas (OUT OF SCOPE)
- Streaming token-by-token output during `arun()` — Phase 6
- Google (Gemini) provider wiring into runtime — Phase 7
- Ollama provider wiring into runtime — Phase 7
- Human-in-the-loop `interrupt` support — not in v1 scope
- `run()` sync wrapper — not provided
</user_constraints>

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| RUNTIME-01 | Agent executes ReAct loop (reason → tool call → observe → reason) | LangGraph 1.1.4 `StateGraph` with `reason_node`, `tool_node`, conditional edges — verified |
| RUNTIME-02 | Agent has max_steps limit (configurable via YAML), prevents infinite loops | `AgentDefinition.max_steps` (default 25) enforced in `reason_node` via step counter; `recursion_limit` in `RunnableConfig` set to `max_steps * 3` as safety net — verified |
| RUNTIME-03 | Tool call failures handled gracefully (log error, continue, no crash) | Manual `try/except` in `tool_node` returns `f"error: {exc}"` as observation; verified working — HIGH confidence |
| RUNTIME-04 | Agent supports structured output (output format schema specifiable in YAML) | Phase 3 returns raw string; schema binding via `llm.with_structured_output()` is deferred to Phase 4+ per CONTEXT.md scope |
| RUNTIME-05 | Agent runtime produces execution logs (reasoning, tool calls, observations per step) | `StepLog` dataclass (8 fields) constructed in `reason_node` and `tool_node`; `arun()` returns `(str, list[StepLog])` — pattern verified |
| TOOLS-01 | System maintains a global ToolRegistry; developers can register custom tools | `ToolRegistry` with decorator API `@registry.tool(name=..., description=...)`; `BaseTool` objects produced for LangGraph — verified |
| TOOLS-02 | Built-in tools: at least 2 (network search, code exec, file I/O) | Phase 3 ships `echo` and `calculator` (safe AST evaluator); both registered via decorator API — verified |
| TOOLS-03 | Every tool has standard interface (name, description, input schema, execute method) | `langchain_core.tools.BaseTool` provides name, description, `args_schema`, `ainvoke()` — verified |
</phase_requirements>

---

## Summary

Phase 3 introduces the core execution engine: a hand-rolled LangGraph 1.1.4 `StateGraph` that implements the ReAct loop. The graph has two custom nodes (`reason_node` and `tool_node`) connected via a conditional edge that routes to tools or terminates. All architectural decisions are locked in CONTEXT.md.

The critical blocker from STATE.md ("Confirm current LangGraph async API shapes and `recursion_limit` default") has been resolved through live installation and introspection. LangGraph 1.1.4 is confirmed installed. The `ainvoke(input, config)` API is stable; `recursion_limit` lives in `RunnableConfig` and defaults to 25. The package version landscape has shifted significantly since STACK.md was written: `langchain-core` is now 1.2.24 (was 0.3.83), `langchain` is 1.2.14 (was 0.3.28), and `langgraph-checkpoint-sqlite` is 3.0.3 (was listed as 2.0.11). LangGraph 1.1.4 itself is unchanged.

Phase 3 does NOT need checkpointing (that is Phase 4+). The `arun()` method compiles the graph without a checkpointer, runs a single completion, and returns `(final_answer, logs)`. The `ToolRegistry` decorator pattern wraps functions into `langchain_core.tools.BaseTool` instances using the `@tool` decorator; `bind_tools()` on the `BaseChatModel` makes the LLM tool-aware.

**Primary recommendation:** Build the module tree (`runtime/`, `tools/`) in Wave 0 (scaffolding + RED tests), implement `StepLog` + `AgentState` + `ToolRegistry` in Wave 1, then wire `reason_node` + `tool_node` + graph compilation in Wave 2. Each wave ends with all tests green.

---

## Standard Stack

### Core (verified via live installation 2026-04-01)

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| langgraph | 1.1.4 | `StateGraph`, conditional edges, `ainvoke`, `astream_events` | Chosen orchestration framework for eeAgentForge; already installed |
| langchain-core | 1.2.24 | `BaseChatModel`, `BaseTool`, `@tool`, `AIMessage`, `SystemMessage`, `add_messages` | Shared abstraction layer; provides tool and message contracts |
| langgraph-checkpoint-sqlite | 3.0.3 | `AsyncSqliteSaver` (Phase 4+ use only) | Installed; not used in Phase 3 but pyproject.toml declares it |
| langchain-anthropic | 1.4.0 | Claude provider (used in integration smoke test) | Already installed; provides `ChatAnthropic` |
| langchain-openai | 1.1.12 | OpenAI provider (used in integration smoke test) | Already installed; provides `ChatOpenAI` |

**Version note:** STACK.md listed `langchain-core ^0.3.83`, `langchain ^0.3.28`. Actual installed versions are 1.2.24 and 1.2.14. The 1.x bump is a major version increase but the `BaseChatModel` / `BaseTool` API surface is stable and backward-compatible. Always import from `langchain_core` (not `langchain`) for base types.

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| pytest-asyncio | 1.3.0 | Async test execution | All Phase 3 tests use `async def`; `asyncio_mode = "auto"` already in pyproject.toml |
| dataclasses (stdlib) | — | `StepLog` definition | Simpler than Pydantic for a pure data-holder; no validation needed |
| ast (stdlib) | — | Safe calculator expression evaluator | AST-based eval prevents code injection |
| datetime (stdlib) | — | UTC timestamps for StepLog | `datetime.now(timezone.utc)` |
| time (stdlib) | — | Wall-clock timing for `duration_ms` | `time.perf_counter()` gives sub-millisecond precision |

### Installation (already done — do not re-run)

```bash
# Already executed during research:
cd eeagentforge
uv add "langgraph>=1.1.4" "langgraph-checkpoint-sqlite>=2.0.11"
# Resolves to: langgraph==1.1.4, langgraph-checkpoint-sqlite==3.0.3
```

The pyproject.toml constraint `langgraph-checkpoint-sqlite>=2.0.11` resolves to 3.0.3. This is correct — no change needed to the constraint.

---

## Architecture Patterns

### Recommended Module Layout

```
eeagentforge/
├── runtime/
│   ├── __init__.py        # exports: AgentRuntime
│   ├── agent.py           # AgentRuntime class: __init__(definition), arun()
│   ├── graph.py           # build_graph(llm, tools, definition) -> CompiledStateGraph
│   ├── nodes.py           # reason_node(), tool_node() — pure functions
│   ├── state.py           # AgentState TypedDict, StepLog dataclass
│   └── step_log.py        # StepLog dataclass (may stay in state.py)
└── tools/
    ├── __init__.py        # exports: ToolRegistry, registry (default singleton)
    ├── registry.py        # ToolRegistry class with decorator API
    └── builtin/
        ├── __init__.py
        ├── echo.py        # echo tool
        └── calculator.py  # calculator tool
tests/
├── runtime/
│   ├── __init__.py
│   ├── conftest.py        # stub_llm fixture, sample AgentDefinition fixtures
│   ├── test_step_log.py   # StepLog construction, field validation
│   ├── test_agent_state.py # AgentState TypedDict field verification
│   ├── test_nodes.py       # reason_node, tool_node in isolation
│   └── test_agent.py       # AgentRuntime.arun() end-to-end
└── tools/
    ├── __init__.py
    ├── conftest.py
    ├── test_registry.py    # ToolRegistry register/get/whitelist
    ├── test_builtin.py     # echo, calculator correctness
    └── test_tool_error.py  # tool exception -> observation string
```

### Pattern 1: Custom AgentState TypedDict

**What:** A `TypedDict` with the `add_messages` reducer for the message list. Phase 3 needs: messages (conversation), steps (counter), logs (accumulated StepLog list), and max_steps (from definition, passed in at graph construction as config or captured via closure).

**When to use:** All nodes read/write only from this state. Never add node-internal scratch variables here (Pitfall from PITFALLS.md).

**Verified imports:**
```python
# Source: live introspection of langgraph 1.1.4
from typing import Annotated, TypedDict
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages

class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    steps: int
    logs: list  # list[StepLog] — typed as list to avoid circular imports
```

Field count: 3 — well within the 12-field hard cap from PITFALLS.md.

**Claude's discretion note:** The `max_steps` value does NOT belong in `AgentState` — it never changes during execution, so it should be captured as a closure variable in the node functions at graph construction time. This keeps state lean and avoids passing a constant through every step.

### Pattern 2: StateGraph Construction with Conditional Edge

**What:** Hand-rolled graph with two nodes and a conditional edge that routes based on whether the last AI message contains tool calls.

**Verified API (langgraph 1.1.4):**
```python
# Source: live introspection 2026-04-01
from langgraph.graph import StateGraph, END, START

def build_graph(llm, tools: dict, max_steps: int):
    # Bind tools to the LLM so it knows their schemas
    llm_with_tools = llm.bind_tools(list(tools.values()))

    # Capture in closures — not in state
    def reason_node(state: AgentState) -> dict:
        ...

    def tool_node(state: AgentState) -> dict:
        ...

    def should_continue(state: AgentState) -> str:
        last_msg = state["messages"][-1]
        if last_msg.tool_calls:
            return "tool_node"
        return END

    graph = StateGraph(AgentState)
    graph.add_node("reason_node", reason_node)
    graph.add_node("tool_node", tool_node)
    graph.add_edge(START, "reason_node")
    graph.add_conditional_edges("reason_node", should_continue)
    graph.add_edge("tool_node", "reason_node")
    return graph.compile()
```

### Pattern 3: ainvoke with recursion_limit

**What:** Pass `recursion_limit` in the `config` dict to `ainvoke`. Set it higher than `max_steps` to ensure custom termination fires first.

**Verified (langgraph 1.1.4):**
```python
# Source: live introspection — recursion_limit is in RunnableConfig
config = {"recursion_limit": definition.max_steps * 3}
result = await compiled_graph.ainvoke(
    {"messages": messages, "steps": 0, "logs": []},
    config=config
)
```

The default `recursion_limit` is 25 (from `langchain_core.runnables.config.DEFAULT_RECURSION_LIMIT`). Setting it to `max_steps * 3` ensures the custom `max_steps` check in `reason_node` fires before `GraphRecursionError` is raised.

### Pattern 4: ToolRegistry Decorator API

**What:** A class that wraps Python functions into `BaseTool` objects using `langchain_core.tools.@tool` decorator, and enforces the YAML whitelist at graph construction time.

**Verified (@tool decorator signature):**
```python
# Source: live introspection of langchain-core 1.2.24
from langchain_core.tools import tool, BaseTool

class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, BaseTool] = {}

    def tool(self, name: str, description: str):
        """Decorator factory that registers a function as a BaseTool."""
        def decorator(fn):
            wrapped = tool(name_or_callable=fn, description=description)
            self._tools[name] = wrapped
            return wrapped
        return decorator

    def get_tools_for_agent(self, whitelist: list[str]) -> dict[str, BaseTool]:
        unknown = set(whitelist) - set(self._tools)
        if unknown:
            raise ValueError(f"Unknown tools in YAML whitelist: {unknown}")
        return {name: self._tools[name] for name in whitelist}

# Singleton (Claude's discretion: singleton is correct — tools are registered at module level)
registry = ToolRegistry()

# Usage:
@registry.tool(name="echo", description="Returns input unchanged.")
def echo(text: str) -> str:
    return text
```

**Singleton vs per-agent:** Use a singleton `registry` instance imported from `eeagentforge.tools`. This matches the pattern described in CONTEXT.md (D-07). `AgentRuntime` calls `registry.get_tools_for_agent(definition.tools)` at construction time to get the whitelisted subset.

### Pattern 5: tool_node Error Isolation (D-09)

**What:** Manually dispatch tools in `tool_node` with `try/except`; return `f"error: {exc}"` as the observation `ToolMessage`. Do NOT use the prebuilt `ToolNode` class — it requires being called from within a graph config context and has a different initialization pattern.

**Verified (manual dispatch confirmed working 2026-04-01):**
```python
from langchain_core.messages import ToolMessage

async def tool_node(state: AgentState) -> dict:
    last_msg = state["messages"][-1]
    tool_messages = []
    for tool_call in last_msg.tool_calls:
        name = tool_call["name"]
        args = tool_call["args"]
        tool_id = tool_call["id"]
        try:
            t = tools[name]  # tools dict captured at construction time
            observation = str(await t.ainvoke(args))
        except Exception as exc:
            observation = f"error: {exc}"  # D-09: error as observation
        tool_messages.append(
            ToolMessage(content=observation, tool_call_id=tool_id)
        )
    return {"messages": tool_messages}
```

**Note on ToolMessage:** The `tool_call_id` links the `ToolMessage` to the specific `AIMessage` tool call. This is required by Anthropic and OpenAI to correctly associate observations with calls in multi-tool steps.

### Pattern 6: StepLog Construction in reason_node

**What:** Capture timing, token count, and reasoning text in `reason_node` after the LLM responds.

```python
import time
from datetime import datetime, timezone

async def reason_node(state: AgentState) -> dict:
    t_start = time.perf_counter()

    # Max steps check (D-16)
    if state["steps"] >= max_steps:
        partial = f"[max_steps reached] Partial result: {state['messages'][-1].content}"
        return {
            "messages": [AIMessage(content=partial)],
            "steps": state["steps"],
            "logs": state["logs"] + [StepLog(
                step=state["steps"] + 1,
                reasoning=partial,
                duration_ms=(time.perf_counter() - t_start) * 1000
            )]
        }

    # Build message list with system prompt
    all_messages = [SystemMessage(content=system_prompt)] + list(state["messages"])
    response: AIMessage = await llm_with_tools.ainvoke(all_messages)

    # Extract token count (D-13: token_count from usage_metadata)
    token_count = None
    if response.usage_metadata:
        token_count = response.usage_metadata.get("total_tokens")

    step_log = StepLog(
        step=state["steps"] + 1,
        reasoning=response.content or "",
        tool_name=response.tool_calls[0]["name"] if response.tool_calls else None,
        tool_input=response.tool_calls[0]["args"] if response.tool_calls else None,
        timestamp=datetime.now(timezone.utc),
        token_count=token_count,
        duration_ms=(time.perf_counter() - t_start) * 1000,
    )

    return {
        "messages": [response],
        "steps": state["steps"] + 1,
        "logs": state["logs"] + [step_log],
    }
```

**Note on usage_metadata:** `AIMessage.usage_metadata` is a `TypedDict` with keys `input_tokens`, `output_tokens`, `total_tokens`. Access via `.get()` since it may be `None` when the provider does not return token counts in the mock/stub.

### Anti-Patterns to Avoid

- **Using prebuilt `ToolNode` class directly:** It raises `ValueError: Missing required config key 'N/A' for 'tools'` when invoked outside a full graph context. Use manual dispatch in `tool_node` per D-03.
- **Putting `max_steps` in `AgentState`:** It is a constant, not a stateful variable. Capture it as a closure in `build_graph()`.
- **Calling `graph.ainvoke()` without `recursion_limit` in config:** The default is 25, which equals the default `max_steps`. Set `recursion_limit = max_steps * 3` so the LangGraph safety net never fires before the custom termination.
- **Using `LangGraph MessagesState`:** It only has `messages`. Phase 3 needs `steps` and `logs` too. Use a custom `AgentState(TypedDict)`.
- **Importing from `langchain.` (not `langchain_core.`):** The 1.x packages moved many base types. Always use `langchain_core.tools`, `langchain_core.messages`, `langchain_core.language_models`.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Tool schema generation from Python function signatures | Custom annotation parser | `@tool` from `langchain_core.tools` | Auto-generates JSON schema from type hints + docstring; handles Pydantic validation; multi-provider compatible |
| Tool-calling format differences between providers | Per-provider `if` branches in nodes | `llm.bind_tools(tools)` on `BaseChatModel` | Each provider's `langchain-*` package handles its own tool format internally |
| Message accumulation with reducer semantics | Custom list append logic | `Annotated[list[BaseMessage], add_messages]` | `add_messages` from `langgraph.graph.message` handles deduplication and append semantics correctly |
| Safe arithmetic evaluation | `eval()` with sanitization attempts | `ast.parse()` + restricted node visitor | `eval()` with sanitization is a security treadmill; AST-based evaluator is safe by construction |
| Async event loop management in tests | Custom asyncio loop setup/teardown | `pytest-asyncio` with `asyncio_mode = "auto"` | Already configured in pyproject.toml; `async def test_*` just works |

**Key insight:** The `@tool` decorator + `bind_tools()` combination is the load-bearing mechanism that makes tool calling work identically across Claude, OpenAI, etc. Never bypass this by hand-building tool schemas.

---

## Common Pitfalls

### Pitfall 1: recursion_limit = max_steps causes GraphRecursionError

**What goes wrong:** The LangGraph `recursion_limit` defaults to 25, which equals the default `max_steps = 25`. When the custom termination check in `reason_node` fires at step 25, the graph has already consumed 25 iterations. LangGraph counts each node execution as an iteration, so `reason_node` + `tool_node` per step means the limit is effectively `max_steps / 2` for a tool-heavy run.

**Why it happens:** The `recursion_limit` counts individual node visits, not logical ReAct steps. A 5-step run with 4 tool calls visits 9 nodes (5 reason + 4 tool).

**How to avoid:** Set `recursion_limit = max_steps * 3` in the `ainvoke` config. This ensures the custom step counter check always fires before LangGraph's safety limit. Verified pattern: `config = {"recursion_limit": definition.max_steps * 3}`.

**Warning signs:** Tests that use `max_steps=5` and run 5 tool calls raise `GraphRecursionError` unexpectedly.

---

### Pitfall 2: ToolMessage requires tool_call_id linkage

**What goes wrong:** A `ToolMessage` without a `tool_call_id` that matches the corresponding `AIMessage.tool_calls[i]["id"]` causes Anthropic API to reject the message sequence with a validation error.

**Why it happens:** The Anthropic API (and OpenAI API) require that every tool result message references the exact call ID from the assistant's tool_call. LangGraph's `add_messages` reducer does not enforce this — it just appends messages.

**How to avoid:** Always construct `ToolMessage(content=observation, tool_call_id=tool_call["id"])`. Extract the ID from `last_msg.tool_calls[i]["id"]`.

**Warning signs:** `anthropic.BadRequestError: tool_use and tool_result ids must match` during integration tests.

---

### Pitfall 3: Empty `content` string vs `None` in AIMessage reasoning

**What goes wrong:** When the LLM makes a tool call, many providers return `AIMessage(content="", tool_calls=[...])` — empty string, not `None`. The `StepLog.reasoning` field should store `""` for tool-call steps, not `None`. The `final_answer` extraction logic must handle both cases.

**Why it happens:** `response.content` is `""` (empty string, falsy) for tool-call-only responses. Naive `if response.content:` check treats this as no reasoning available.

**How to avoid:** Use `reasoning = response.content or ""` when constructing `StepLog`. Extract `final_answer` as the content of the last `AIMessage` where `not msg.tool_calls`.

**Warning signs:** `final_answer` is empty string in `arun()` return even though the agent completed.

---

### Pitfall 4: langchain_core 1.x usage_metadata is a TypedDict, not an object

**What goes wrong:** Code tries `response.usage_metadata.total_tokens` (attribute access) when `usage_metadata` is a `TypedDict` (dict-like). This raises `AttributeError` at runtime.

**Why it happens:** `UsageMetadata` in `langchain_core.messages.ai` is annotated as a `TypedDict`, not a Pydantic model. Keys must be accessed with `["total_tokens"]` or `.get("total_tokens")`.

**How to avoid:** Always use `response.usage_metadata.get("total_tokens")` or check `if response.usage_metadata` first. Verified: `usage_metadata` has keys `input_tokens`, `output_tokens`, `total_tokens`.

**Warning signs:** `AttributeError: 'dict' object has no attribute 'total_tokens'` in `reason_node`.

---

### Pitfall 5: ToolRegistry singleton vs module import order

**What goes wrong:** The built-in tools module must be imported before any agent is constructed, otherwise the built-in tools are not registered in the singleton. If `from eeagentforge.tools import registry` is done before `from eeagentforge.tools.builtin import echo, calculator`, the whitelist check fails for `echo` and `calculator`.

**Why it happens:** Python module import order matters for side-effect-based registration patterns. Built-in tools register themselves via `@registry.tool(...)` when their modules are imported.

**How to avoid:** The `tools/__init__.py` MUST import the builtin modules to trigger registration before the registry is exported. Pattern: `from eeagentforge.tools.builtin import echo, calculator` at the bottom of `tools/__init__.py`.

**Warning signs:** `ValueError: Unknown tools in YAML whitelist: {'echo'}` even though `echo` is a built-in tool.

---

### Pitfall 6: pytest-asyncio 1.3.0 requires `asyncio_mode = "auto"` in config

**What goes wrong:** Without `asyncio_mode = "auto"`, async test functions are silently treated as sync functions that return coroutines, always passing. The test does not actually execute the async code.

**Why it happens:** pytest-asyncio changed its default behavior in 0.21+. The legacy "auto" detection was removed; explicit configuration is required.

**How to avoid:** `asyncio_mode = "auto"` is already in pyproject.toml `[tool.pytest.ini_options]`. Do not change it. All Phase 3 test files use `async def test_*` without any decorator.

**Warning signs:** Tests pass when the LLM mock is not set up, or `await` calls in tests are never actually reached.

---

## Code Examples

Verified patterns from live introspection of installed packages (2026-04-01):

### StateGraph construction

```python
# Source: live introspection, langgraph 1.1.4
from langgraph.graph import StateGraph, END, START
from langgraph.graph.message import add_messages
from typing import Annotated, TypedDict
from langchain_core.messages import BaseMessage

class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    steps: int
    logs: list  # list[StepLog]

graph = StateGraph(AgentState)
graph.add_node("reason_node", reason_fn)
graph.add_node("tool_node", tool_fn)
graph.add_edge(START, "reason_node")
graph.add_conditional_edges("reason_node", should_continue)
graph.add_edge("tool_node", "reason_node")
compiled = graph.compile()  # no checkpointer for Phase 3
```

### ainvoke with recursion_limit

```python
# Source: live introspection, langgraph 1.1.4
config = {"recursion_limit": definition.max_steps * 3}
result = await compiled.ainvoke(
    {"messages": messages, "steps": 0, "logs": []},
    config=config
)
```

### @tool decorator

```python
# Source: live introspection, langchain-core 1.2.24
from langchain_core.tools import tool

@tool
async def echo(text: str) -> str:
    """Returns the input text unchanged. Useful for testing tool call path."""
    return text

# Result: BaseTool with name="echo", description from docstring, schema from type hints
# Invocation: await echo.ainvoke({"text": "hello"}) -> "hello"
```

### bind_tools on BaseChatModel

```python
# Source: live introspection, langchain-core 1.2.24
tools: list[BaseTool] = [echo, calculator]
llm_with_tools = llm.bind_tools(tools)
# llm_with_tools is a Runnable[LanguageModelInput, AIMessage]
# LLM can now emit tool_calls in its AIMessage
```

### StepLog dataclass (D-13)

```python
# Source: verified dataclass construction 2026-04-01
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

@dataclass
class StepLog:
    step: int
    reasoning: str
    tool_name: Optional[str] = None
    tool_input: Optional[dict] = None
    observation: Optional[str] = None
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    token_count: Optional[int] = None
    duration_ms: float = 0.0
```

### Test mock strategy (Claude's discretion)

The established pattern from Phase 2 is `patch.object(ProviderClass, '_generate')`. For Phase 3, extend this to mock at the LLM level without touching LangGraph internals:

```python
# Source: pattern from tests/providers/conftest.py (Phase 2)
from unittest.mock import patch, MagicMock
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

def make_llm_response(content: str, tool_calls=None) -> ChatResult:
    msg = AIMessage(content=content, tool_calls=tool_calls or [])
    return ChatResult(generations=[ChatGeneration(message=msg)])

# In test:
with patch.object(AnthropicProvider, '_generate', return_value=make_llm_response("hello")):
    result, logs = await agent.arun([HumanMessage(content="hi")])
```

For nodes tested in isolation, pass a stub `llm` object instead of patching:

```python
from unittest.mock import AsyncMock
stub_llm = AsyncMock()
stub_llm.ainvoke.return_value = AIMessage(content="Final answer: 42")
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `AgentExecutor` from langchain | `StateGraph` from langgraph | LangGraph 1.0 (2024) | Checkpointing, streaming, interruption are graph-native |
| `langchain_core 0.3.x` | `langchain_core 1.2.x` | Jan 2026 | Major version bump; API surface compatible but import paths stable; always import from `langchain_core` |
| `langgraph-checkpoint-sqlite 2.0.x` | `langgraph-checkpoint-sqlite 3.0.x` | Jan 2026 | `AsyncSqliteSaver.from_conn_string()` is now an `@asynccontextmanager`; not used in Phase 3 |
| `create_react_agent` prebuilt | Hand-rolled `StateGraph` (D-01) | Project decision | Custom nodes make Phase 4 memory injection a closure addition, not a graph refactor |

**Deprecated/outdated:**
- `ConversationBufferMemory`, `AgentExecutor`, `LLMChain`: All legacy, do not import.
- `langchain.llms.*`: Removed from 1.x. Only `langchain_core.language_models` and provider packages.
- `ToolNode` from `langgraph.prebuilt`: Valid for prebuilt graphs but not compatible with standalone invocation pattern used in Phase 3 manual tool dispatch (D-03).

---

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Python | Runtime | Yes | 3.11.15 | — |
| uv | Package management | Yes | 0.9.8 | — |
| langgraph | Core orchestration | Yes (installed) | 1.1.4 | — |
| langchain-core | Base abstractions | Yes (installed) | 1.2.24 | — |
| langchain-anthropic | Claude provider (tests) | Yes (installed) | 1.4.0 | Use OpenAI stub |
| langchain-openai | OpenAI provider (tests) | Yes (installed) | 1.1.12 | Use Anthropic stub |
| langgraph-checkpoint-sqlite | Future checkpointing | Yes (installed) | 3.0.3 | — |
| pytest-asyncio | Async test execution | Yes (installed) | 1.3.0 | — |
| Network/LLM APIs | Integration tests only | Not required for CI | — | All tests use mocks/stubs |

**Missing dependencies with no fallback:** None.

**Missing dependencies with fallback:** None. All Phase 3 dependencies are either stdlib or already installed.

---

## Validation Architecture

### Test Framework

| Property | Value |
|----------|-------|
| Framework | pytest 8.x + pytest-asyncio 1.3.0 |
| Config file | pyproject.toml `[tool.pytest.ini_options]` |
| Quick run command | `cd eeagentforge && uv run pytest tests/runtime/ tests/tools/ -x -q` |
| Full suite command | `cd eeagentforge && uv run pytest tests/ -q` |

### Phase Requirements to Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| RUNTIME-01 | Agent completes a multi-step task requiring a tool call | integration | `pytest tests/runtime/test_agent.py::test_react_loop_with_tool_call -x` | Wave 0 |
| RUNTIME-02 | max_steps exceeded returns partial result, no infinite loop | unit | `pytest tests/runtime/test_agent.py::test_max_steps_terminates -x` | Wave 0 |
| RUNTIME-03 | Tool exception returns error observation, agent continues | unit | `pytest tests/tools/test_tool_error.py::test_error_returned_as_observation -x` | Wave 0 |
| RUNTIME-04 | (Deferred to Phase 4+ per CONTEXT.md scope) | — | — | N/A |
| RUNTIME-05 | Every step produces a StepLog with 8 fields populated | unit | `pytest tests/runtime/test_step_log.py -x` | Wave 0 |
| TOOLS-01 | ToolRegistry.register() makes tool available; whitelist enforced | unit | `pytest tests/tools/test_registry.py -x` | Wave 0 |
| TOOLS-02 | echo returns input; calculator evaluates arithmetic | unit | `pytest tests/tools/test_builtin.py -x` | Wave 0 |
| TOOLS-03 | BaseTool interface: name, description, args_schema, ainvoke | unit | `pytest tests/tools/test_registry.py::test_tool_has_standard_interface -x` | Wave 0 |

### Sampling Rate

- **Per task commit:** `cd eeagentforge && uv run pytest tests/runtime/ tests/tools/ -x -q`
- **Per wave merge:** `cd eeagentforge && uv run pytest tests/ -q`
- **Phase gate:** Full suite green (all 29 existing + all Phase 3 new tests) before `/gsd:verify-work`

### Wave 0 Gaps

- [ ] `tests/runtime/__init__.py` — package init
- [ ] `tests/runtime/conftest.py` — `stub_llm` fixture, `make_agent_definition` fixture
- [ ] `tests/runtime/test_step_log.py` — covers RUNTIME-05 (StepLog 8-field construction)
- [ ] `tests/runtime/test_agent_state.py` — verifies AgentState TypedDict field names
- [ ] `tests/runtime/test_nodes.py` — reason_node and tool_node in isolation (RUNTIME-01, RUNTIME-02, RUNTIME-03)
- [ ] `tests/runtime/test_agent.py` — AgentRuntime.arun() end-to-end (RUNTIME-01 success criterion)
- [ ] `tests/tools/__init__.py` — package init
- [ ] `tests/tools/conftest.py` — shared tool fixtures
- [ ] `tests/tools/test_registry.py` — covers TOOLS-01, TOOLS-03
- [ ] `tests/tools/test_builtin.py` — covers TOOLS-02 (echo and calculator)
- [ ] `tests/tools/test_tool_error.py` — covers RUNTIME-03

---

## Project Constraints (from CLAUDE.md)

| Constraint | Source | Enforcement |
|------------|--------|-------------|
| Python + LangGraph + mem0 + FastAPI + React — no alternates | CLAUDE.md Project > Constraints | Use LangGraph 1.1.4 only; no AutoGen/CrewAI |
| LLM must be specified via config, not hardcoded | CLAUDE.md | AgentRuntime takes `AgentDefinition`, calls `get_llm()` |
| All features configurable via YAML | CLAUDE.md | tools whitelist, max_steps, system_prompt from AgentDefinition |
| v1 scope: framework + 1 agent + management UI | CLAUDE.md | Phase 3 stops at runtime; no FastAPI wrapping |
| No hardcoded secrets | CLAUDE.md Security | Tests use monkeypatch dummy keys (Phase 2 pattern) |
| TDD: test first, minimum code to pass | CLAUDE.md TDD Mandate | Wave 0 creates RED tests; implementation in Wave 1/2 |
| 80% test coverage | testing.md rule | All requirements mapped to specific test functions |
| Immutable patterns, small files (200-400 lines) | coding-style.md | State dict updates return new dicts; each module ≤ 400 lines |
| `yaml.safe_load()` only | CLAUDE.md | Not applicable to Phase 3 (no YAML reading in runtime) |
| `AgentExecutor` forbidden | CLAUDE.md What NOT to Use | Use `StateGraph` only |
| `ConversationBufferMemory` forbidden | CLAUDE.md What NOT to Use | Use LangGraph state + messages |

---

## Open Questions

1. **RUNTIME-04: Structured output scope in Phase 3**
   - What we know: CONTEXT.md deferred structured output to Phase 4+. REQUIREMENTS.md lists RUNTIME-04 as Phase 3.
   - What's unclear: The plan will show RUNTIME-04 as "stub only" — `arun()` returns a raw string; schema enforcement is added in Phase 4 when the full agent factory has more context.
   - Recommendation: Mark RUNTIME-04 as "interface defined, not enforced" in Phase 3. Add an optional `output_schema: dict | None` parameter to `arun()` that is accepted but ignored. This makes Phase 4 a non-breaking extension.

2. **ToolRegistry singleton footgun across test isolation**
   - What we know: A module-level singleton means tests that register tools affect each other if the singleton is shared.
   - What's unclear: Whether pytest isolation is sufficient or whether `ToolRegistry` needs a `reset()` method for tests.
   - Recommendation: Add a `ToolRegistry.clear()` or use a fresh `ToolRegistry()` instance in test fixtures. The singleton default `registry` is for production use; tests should use `ToolRegistry()` instances directly.

3. **ToolMessage observation in StepLog**
   - What we know: D-13 says `observation: str | None` is populated in `StepLog`. But `tool_node` executes tools; `reason_node` constructs `StepLog` before tool execution.
   - What's unclear: Whether `observation` is populated in `reason_node` (from the previous step's tool result) or in `tool_node`.
   - Recommendation: The `observation` for step N is the tool result from `tool_node` for the tool call made in `reason_node` step N. It is populated in `tool_node` and returned as a separate `StepLog` entry, OR the `reason_node` at step N+1 reads the `ToolMessage` from the previous `tool_node` execution and appends the observation to the previous log entry. The cleaner pattern: `tool_node` creates its own `StepLog` entry with `observation` set; the log list thus has one entry per LLM call AND one entry per tool execution. Plan should clarify this.

---

## Sources

### Primary (HIGH confidence)
- Live package introspection via `uv run python` in eeagentforge virtualenv — all API signatures, import paths, version numbers verified 2026-04-01
- PyPI JSON API via `urllib.request` — version verification for all packages
- `langchain_core.runnables.config.DEFAULT_RECURSION_LIMIT = 25` — confirmed via live Python
- `ToolNode.__init__` signature with `handle_tool_errors` — confirmed via `inspect.getsource`
- `BaseChatModel.bind_tools()` signature — confirmed via `inspect.signature`
- `AIMessage.usage_metadata` field structure — confirmed via `model_fields` and `UsageMetadata.__annotations__`

### Secondary (MEDIUM confidence)
- PITFALLS.md AgentState god-object warning (12-field cap) — project planning doc
- ARCHITECTURE.md module layout recommendations — project planning doc, partially superseded by CONTEXT.md decisions
- Phase 2 test mock pattern (`patch.object(ProviderClass, '_generate')`) — existing codebase pattern

### Tertiary (LOW confidence)
- None in this research session. All critical claims verified via live introspection.

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all versions confirmed via PyPI JSON API and live installation
- Architecture: HIGH — all patterns verified via live introspection against installed packages
- Pitfalls: HIGH — pitfalls 1-3 verified via live code execution; pitfalls 4-6 verified via source inspection
- Open questions: MEDIUM — design tradeoffs that require planner decision, not factual uncertainty

**Research date:** 2026-04-01
**Valid until:** 2026-05-01 (langgraph and langchain-core are fast-moving; re-verify if > 30 days since research)
