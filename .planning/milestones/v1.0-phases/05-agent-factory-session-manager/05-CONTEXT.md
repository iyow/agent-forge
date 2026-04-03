# Phase 5: Agent Factory + Session Manager - Context

**Gathered:** 2026-04-02
**Status:** Ready for planning

<domain>
## Phase Boundary

Extract `AgentFactory` + `AgentRegistry` abstractions on top of the proven `AgentRuntime` from Phases 3–4.
Wire in LangGraph's `AsyncSqliteSaver` checkpointer to give each conversation a stable `session_id`
that maps 1:1 to a LangGraph `thread_id`. Phase 6 (FastAPI) consumes these abstractions directly.

**In scope:** `AgentFactory.build()` static method, `AgentRegistry` global singleton (scan + dynamic register),
`arun(session_id=...)` param + return-type extension, `AsyncSqliteSaver` at `.checkpoints/agents.db`.

**Out of scope:** REST API endpoints (Phase 6), Web UI (Phase 7), additional LLM providers (Phase 7),
`top_k` YAML configurability (deferred from Phase 4, may fold in Phase 6+).

</domain>

<decisions>
## Implementation Decisions

### Factory API 形状

- **D-01:** `AgentFactory.build(yaml_path: str) -> AgentRuntime` — 静态方法，传完整 YAML 文件路径，返回 `AgentRuntime` 实例（不引入新的包装类型）。
- **D-02:** 每次调用 `build()` 都创建新的 `AgentRuntime` 实例，不缓存。调用方（Phase 6）自行管理生命周期。
- **D-03:** YAML 加载失败（路径不存在 / schema 非法）时，`build()` 主动抛出 `ValueError` 或 `ValidationError`，不返回 `None`。
- **D-04:** `AgentFactory.build()` 是静态方法，不需要实例化 `AgentFactory`：`runtime = AgentFactory.build("agents/echo.yaml")`。

### 会话 ID 所有权

- **D-05:** `AgentRuntime.arun()` 增加 `session_id: str | None = None` 参数。不传则自动生成 UUID4，使每次调用成为新会话。
- **D-06:** `arun()` 返回值扩展为 `(answer: str, logs: list[StepLog], session_id: str)` 三元组。Phase 6 可将 `session_id` 包含在 API 响应中返回给客户端。
- **D-07:** `session_id` 就是 LangGraph 的 `thread_id`。`arun()` 内部直接将 `session_id` 作为 `config["configurable"]["thread_id"]` 传入图执行。同一 `session_id` 再次调用 `arun()` 即可延续该会话的对话历史。

### Registry 初始化

- **D-08:** `AgentRegistry` 是全局单例，暴露以下接口：
  - `register(yaml_path: str)` — 显式注册单个 Agent，Phase 6 的 `POST /agents` 调用此方法
  - `scan_dir(agents_dir: str)` — 批量注册目录下所有 `.yaml` 文件，本质是循环调用 `register()`
  - `get(agent_id: str) -> AgentDefinition` — 按 agent_id 查询
  - `list_all() -> list[AgentDefinition]` — 返回所有已注册 Agent 的 `AgentDefinition` 列表
  - `unregister(agent_id: str)` — 移除注册（Phase 6 的 `DELETE /agents/{id}` 备用）
- **D-09:** Registry 内部仅存储 `AgentDefinition`，不创建 `AgentRuntime`。运行时实例由调用方通过 `AgentFactory.build()` 按需创建。
- **D-10:** `list_all()` 返回 `list[AgentDefinition]`，不引入新的 `AgentSummary` 类型。Phase 6 直接用 Pydantic 序列化。

### Checkpointer 存储

- **D-11:** SQLite 文件路径默认为 `.checkpoints/agents.db`，可通过环境变量 `CHECKPOINTS_DB_PATH` 覆盖。所有 Agent 和 session 共享同一个 DB 文件。
- **D-12:** LangGraph 通过 `thread_id`（= `session_id`）隔离各会话状态，共享 DB 不会导致数据混合。
- **D-13:** `AsyncSqliteSaver` 的生命周期管理由 Claude 决定（实现细节）。推荐全局单例 checkpointer，在应用启动时初始化，所有 `AgentRuntime` 共享同一 `AsyncSqliteSaver` 实例。

### Claude's Discretion

- `AsyncSqliteSaver` 具体的初始化模式（`async with` 上下文管理器 vs 全局单例）
- `AgentRuntime` 构造函数如何接受可选的 `checkpointer` 参数（便于测试时注入 mock）
- `.checkpoints/` 目录不存在时的自动创建逻辑
- `session_id` 自动生成时的具体实现（`uuid.uuid4()` 还是其他）

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Phase Contracts (Inputs to Phase 5)

- `.planning/phases/03-core-agent-runtime/03-CONTEXT.md` — `AgentRuntime.arun()` 当前签名：`(messages, output_schema=None) -> (str, list[StepLog])`；Phase 5 扩展此签名
- `.planning/phases/04-memory-integration/04-CONTEXT.md` — LangGraph checkpointer 明确推迟到 Phase 5（D-04 "LangGraph checkpointer is NOT added in Phase 4"）
- `eeagentforge/eeagentforge/runtime/agent.py` — `AgentRuntime` 当前实现，`arun()` 中 `config = {"recursion_limit": ...}` 是扩展 `session_id` 的插入点
- `eeagentforge/eeagentforge/config/models.py` — `AgentDefinition` schema，`agent_id` 字段是 Registry 的 key

### Runtime Source (Integration Points)

- `eeagentforge/eeagentforge/runtime/graph.py` — `build_graph(llm, tools, definition)` — Phase 5 需要传入 `checkpointer` 参数
- `eeagentforge/eeagentforge/runtime/agent.py` — `AgentRuntime.__init__()` 中 `build_graph()` 调用需要注入 checkpointer；`arun()` 的 `config` dict 需要增加 `configurable.thread_id`

### Requirements

- `.planning/REQUIREMENTS.md` §CONFIG-01, CONFIG-02 — 通过 factory 端到端验证配置系统
- `.planning/REQUIREMENTS.md` §RUNTIME-01 — 通过 factory 端到端测试 ReAct 循环

### Technology Stack

- `.planning/research/STACK.md` §State Persistence — `langgraph-checkpoint-sqlite ^2.0.11`，`AsyncSqliteSaver`；注意 Phase 5 需要将此依赖加入 `pyproject.toml`

### Roadmap

- `.planning/ROADMAP.md` §Phase 5 — 3 条成功标准定义 "done"

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets

- `eeagentforge/eeagentforge/runtime/agent.py` — `AgentRuntime.__init__()` 已有 `llm` 和 `registry` 可注入参数，同样模式可用于注入 `checkpointer`
- `eeagentforge/eeagentforge/config/loader.py` — `AgentDefinition.from_yaml(path)` 已实现 YAML 加载 + Pydantic 验证；`AgentFactory.build()` 内部直接调用
- `eeagentforge/eeagentforge/runtime/graph.py` — `build_graph()` 当前不传 `checkpointer`；Phase 5 需在此函数签名加 `checkpointer=None` 参数并传入 `.compile(checkpointer=checkpointer)`
- `eeagentforge/agents/echo_agent.yaml` 和 `calculator_agent.yaml` — 现有的两个示例 Agent，`agent_id` 字段已存在，可直接用于 Registry 测试

### Established Patterns

- 依赖注入：`AgentRuntime(definition, llm=None, registry=None)` — Phase 5 应保持相同模式：`AgentRuntime(definition, llm=None, registry=None, checkpointer=None)`，测试时注入 mock checkpointer
- Lazy import：providers 和 tools 使用 lazy import 避免循环依赖——checkpointer 也应使用同样模式
- Pydantic v2 `BaseModel` + `ConfigDict(extra='forbid')` — `AgentDefinition` 已锁定，Phase 5 不得修改其 schema

### Integration Points

- `build_graph()` 在 `graph.py`：增加 `checkpointer` 参数并传给 `graph.compile(checkpointer=checkpointer)`
- `AgentRuntime.arun()` 在 `agent.py`：`config` dict 从 `{"recursion_limit": ...}` 扩展为 `{"recursion_limit": ..., "configurable": {"thread_id": session_id}}`
- `AgentRuntime.arun()` 返回值：从 `(str, list[StepLog])` 扩展为 `(str, list[StepLog], str)`（第三项为 session_id）
- `pyproject.toml`：新增 `langgraph-checkpoint-sqlite>=2.0.11` 依赖

</code_context>

<specifics>
## Specific Ideas

- `AgentFactory` 和 `AgentRegistry` 应放在独立模块 `eeagentforge/factory/`，保持 `runtime/` 模块职责单一
- `AgentRegistry` 单例通过模块级变量暴露：`from eeagentforge.factory import registry`，与现有 `from eeagentforge.tools import registry` 模式一致
- 测试时，`build()` 传入 stub LLM 的方式需要保持可行——可考虑 `AgentFactory.build(yaml_path, llm=None, checkpointer=None)` 额外参数用于测试注入

</specifics>

<deferred>
## Deferred Ideas

- `top_k` 提升为 YAML 可配置字段（`AgentDefinition.memory.top_k`）——继续推迟到 Phase 6+
- `AgentRegistry.watch_dir()` 文件系统热重载——v2+
- `SessionManager` 独立类（显式管理 session 生命周期）——v1 不需要，Phase 6 直接用 `arun(session_id=...)` 即可
- 每 Agent 独立 SQLite DB 文件——v2 多租户场景再考虑

### Reviewed Todos (not folded)

无匹配 Todo。

</deferred>

---

*Phase: 05-agent-factory-session-manager*
*Context gathered: 2026-04-02*
