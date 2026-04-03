# Phase 6: FastAPI API + Streaming - Context

**Gathered:** 2026-04-02
**Status:** Ready for planning

<domain>
## Phase Boundary

Expose the proven AgentFactory + AgentRegistry abstractions as a documented REST API.
Clients can list, register, delete, and chat with agents over HTTP. Chat responses
stream in real time via Server-Sent Events (SSE). No Web UI (Phase 7).

**In scope:** FastAPI app, 6 REST endpoints, SSE streaming chat, auto-generated OpenAPI docs,
startup auto-scan of agents/ directory, CORS middleware, consistent error response format.

**Out of scope:** React Web UI (Phase 7), Gemini/Ollama providers (Phase 7), multi-user auth
(v1 out of scope), per-agent SQLite files (v2+), LLM token streaming (Phase 6 streams per-step,
not per-token).

</domain>

<decisions>
## Implementation Decisions

### Endpoints 列表

- **D-01:** Phase 6 实现以下 6 个 REST 端点：
  - `GET /agents` — 列出所有已注册 Agent（name, model, tool_count, memory_strategy）
  - `GET /agents/{agent_id}` — 返回单个 Agent 的完整 AgentDefinition 详情
  - `POST /agents` — 动态注册新 Agent（传 YAML 内容）
  - `DELETE /agents/{agent_id}` — 移除已注册 Agent
  - `POST /agents/{agent_id}/chat` — 发起对话，返回 SSE 流式响应
  - `GET /docs` — FastAPI 自动生成的 OpenAPI 文档（默认行为，无需额外配置）

### SSE 流式事件设计

- **D-02:** Chat 端点（`POST /agents/{agent_id}/chat`）返回 `text/event-stream` SSE 响应。
- **D-03:** SSE 事件类型只有两种：`step` 和 `done`。
  - `step` 事件：每完成一个 ReAct reasoning step 时发出，携带 StepLog 内容
  - `done` 事件：所有 steps 完成后发出，携带最终答案和 session_id
- **D-04:** 事件数据格式（JSON 序列化）：
  ```
  event: step
  data: {"step": 1, "reasoning": "...", "tool_name": "calculator", "tool_input": {...},
         "observation": "4", "duration_ms": 120, "timestamp": "2026-04-02T..."}

  event: step
  data: {"step": 2, "reasoning": "答案是 4", "tool_name": null, "tool_input": null,
         "observation": null, "duration_ms": 80, "timestamp": "2026-04-02T..."}

  event: done
  data: {"answer": "答案是 4", "session_id": "uuid-xxx", "total_steps": 2}
  ```
- **D-05:** 实现方式：利用 LangGraph `astream_events()` 过滤 `on_chain_end` / `on_tool_end` 事件逐步推送，或者采用 `arun()` 但在 nodes.py 中将每步 StepLog 写入队列、FastAPI 端点异步消费队列。具体实现方式由 Claude 决定（见 Claude's Discretion）。
- **D-06:** 如果客户端断开 SSE 连接，`arun()` 继续运行到完成，结果丢弃。v1 单用户场景无需中断逻辑。

### 会话与多轮对话设计

- **D-07:** Chat 请求体格式：
  ```json
  {
    "message": "你好，帮我计算 2+2",
    "session_id": null
  }
  ```
  `session_id` 可选，传 null 或省略时服务端自动生成 UUID4（利用现有 `arun()` 逻辑）。
- **D-08:** `done` 事件中包含 `session_id`。客户端首次调用后从 `done` 事件取得 session_id，后续调用时在请求体中带上，实现多轮对话历史延续（通过 LangGraph checkpointer 管理状态）。
- **D-09:** 服务端不在 API 层面维护 session → agent_id 的映射。同一 session_id 只能用于创建它的同一个 agent_id，否则 LangGraph thread 内容不匹配（由调用方保证）。

### POST /agents YAML 上传格式

- **D-10:** 请求体为 JSON，包含 `yaml_content` 字段：
  ```json
  {
    "yaml_content": "agent_id: my-agent\nmodel: anthropic/claude-opus-4-6\n..."
  }
  ```
  标准 JSON API 风格，易于 curl 测试和前端 fetch 调用。
- **D-11:** 成功响应：201 Created，返回被注册 Agent 的 AgentDefinition（JSON）。
- **D-12:** 如果 `agent_id` 已存在，返回 `409 Conflict`，带统一错误响应格式（见 D-15）。

### 服务启动 / Agent 初始化策略

- **D-13:** FastAPI 使用 lifespan 事件（`@asynccontextmanager lifespan`），应用启动时自动调用 `registry.scan_dir(agents_dir)`，扫描 `agents/` 目录下所有 `.yaml` 文件。
- **D-14:** `agents_dir` 路径通过环境变量 `AGENTS_DIR` 配置，默认值为 `"agents"`（相对于应用启动目录）。

### 错误响应格式

- **D-15:** 所有 API 错误使用统一 JSON 结构：
  ```json
  {
    "error": {
      "code": "agent_not_found",
      "message": "Agent 'foo' not registered",
      "details": null
    }
  }
  ```
  常见错误码：`agent_not_found`（404）、`agent_already_exists`（409）、`invalid_yaml`（422）、`llm_error`（500）、`validation_error`（422）。

### CORS 配置

- **D-16:** Phase 6 添加 FastAPI `CORSMiddleware`，开发模式允许所有来源（`allow_origins=["*"]`）。
  Phase 7 集成 React UI 时可收紧为具体来源。

### Claude's Discretion

- `arun()` 的 SSE 适配方式：是修改 AgentRuntime 暴露 `astream()` 方法（返回 AsyncGenerator），还是在 FastAPI 端点内直接调用 `graph.astream_events()` 绕过 `arun()`。前者更干净，后者改动更少。
- Pydantic 请求/响应 schema 的命名约定（`ChatRequest`, `AgentListResponse`, etc.）
- FastAPI app 的模块组织（单文件 `main.py` vs `routers/` 目录）
- uvicorn 启动脚本位置（`main.py` 底部 vs 独立启动命令）

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Phase Contracts (Inputs to Phase 6)

- `.planning/phases/05-agent-factory-session-manager/05-CONTEXT.md` — `AgentFactory.build()` 静态方法合约、`AgentRegistry` 接口（list_all/register/unregister/scan_dir）、`arun()` 三元组返回签名
- `eeagentforge/eeagentforge/factory/__init__.py` — `AgentFactory`, `AgentRegistry`, `registry`, `get_checkpointer` 公开 API
- `eeagentforge/eeagentforge/factory/agent_registry.py` — `AgentRegistry` 实现：`register()`, `scan_dir()`, `get()`, `list_all()`, `unregister()`
- `eeagentforge/eeagentforge/runtime/agent.py` — `AgentRuntime.arun()` 当前签名和实现（3-tuple 返回）
- `eeagentforge/eeagentforge/runtime/state.py` — `StepLog` dataclass 结构（SSE step 事件的 payload 来源）

### Requirements

- `.planning/REQUIREMENTS.md` §API-01–05 — Phase 6 的 5 个验收标准

### Technology Stack

- `.planning/research/STACK.md` §API Layer — `fastapi ^0.135.2`, `uvicorn ^0.42.0`, `pydantic ^2.12.5`, `pydantic-settings ^2.11.0`, `websockets ^15.0.1`；FastAPI async-native 设计与 LangGraph `.astream()` / `.astream_events()` 直接配合
- `.planning/research/STACK.md` §What NOT to Use — 不在生产中同时运行独立 FastAPI 和 React dev server（v1 用 StaticFiles）

### Roadmap

- `.planning/ROADMAP.md` §Phase 6 — 5 条成功标准定义 "done"

No external specs beyond planning docs above.

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets

- `eeagentforge/eeagentforge/factory/__init__.py` — `registry`（模块级单例）和 `AgentFactory.build()` 是 Phase 6 端点的直接依赖
- `eeagentforge/eeagentforge/runtime/agent.py` — `AgentRuntime.arun(messages, session_id=None)` 已是 async，FastAPI 端点直接 `await`
- `eeagentforge/eeagentforge/runtime/state.py` — `StepLog` 已是 dataclass，Phase 6 需要序列化为 JSON（考虑 `dataclasses.asdict()` 或 Pydantic 包装）
- `eeagentforge/agents/echo_agent.yaml` + `calculator_agent.yaml` — 现有两个示例 Agent，自动扫描 agents/ 后这两个立即可用

### Established Patterns

- Async-first：所有 LLM 调用已是 `await`，FastAPI `async def` 路由直接 `await runtime.arun(...)`，无需线程池
- 依赖注入：`AgentRuntime(definition, llm=None, registry=None, checkpointer=None)` — 测试时可注入 stub
- Pydantic v2 `BaseModel` + `ConfigDict(extra='forbid')` — 继续用于请求/响应 schema
- Mock/stub 测试：`patch.object()` 已建立，Phase 6 测试同样 mock `AgentRuntime.arun()`，不发真实 LLM 请求

### Integration Points

- `pyproject.toml`：需要添加 `fastapi>=0.135.2`、`uvicorn[standard]>=0.42.0`（uvloop 性能）、`python-multipart>=0.0.20`（FastAPI 表单支持）、`pydantic-settings>=2.11.0`（环境变量配置）
- `eeagentforge/eeagentforge/factory/agent_registry.py`：Phase 6 直接调用 `registry.unregister(agent_id)` 实现 DELETE 端点（方法已存在于 Phase 5）
- 新增模块建议：`eeagentforge/eeagentforge/api/` — 存放 `main.py`（FastAPI app）、`routers/agents.py`（路由）、`schemas.py`（Pydantic 请求/响应模型）

</code_context>

<specifics>
## Specific Ideas

- **curl 验证 SSE**：`curl -N -X POST http://localhost:8000/agents/echo-agent/chat -H "Content-Type: application/json" -d '{"message":"hello"}' --no-buffer` — 这是 Success Criteria 4 的验证命令，planner 应在验收测试中包含此命令。
- **FastAPI lifespan 模式**（Phase 6 应使用新版 lifespan，而非废弃的 `startup` 事件）：
  ```python
  from contextlib import asynccontextmanager
  @asynccontextmanager
  async def lifespan(app: FastAPI):
      registry.scan_dir(settings.agents_dir)
      await get_checkpointer()  # warm up checkpointer
      yield
  app = FastAPI(lifespan=lifespan)
  ```
- **StepLog 的 datetime 序列化**：`StepLog.timestamp` 是 `datetime` 对象，JSON 序列化时需 `.isoformat()`，Pydantic v2 自动处理 datetime 字段。

</specifics>

<deferred>
## Deferred Ideas

- **LLM token 流**（打字机效果）— Phase 6 只做 step 级别流式；token 级别流需要 `astream_events()` 过滤 `on_llm_new_token`，留到 Phase 7 或 v2 再加
- **客户端断开时中断 arun()** — v1 单用户，不值得引入取消逻辑；v2 高并发场景再考虑
- **Session 历史查询端点**（`GET /agents/{id}/sessions/{session_id}`）— Phase 7 UI 需要，届时通过 LangGraph checkpointer 查询 SQLite
- **静态文件服务**（FastAPI StaticFiles 伺服 React build）— Phase 7 实现；Phase 6 只做纯 API
- **生产级 CORS 来源收紧** — Phase 7 前端集成时从 `allow_origins=["*"]` 改为具体域名
- **`top_k` YAML 可配置化** — 继续从 Phase 4 推迟

### Reviewed Todos (not folded)

无匹配 Todo。

</deferred>

---

*Phase: 06-fastapi-api-streaming*
*Context gathered: 2026-04-02*
