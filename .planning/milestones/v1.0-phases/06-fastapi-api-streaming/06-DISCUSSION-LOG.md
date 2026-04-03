# Phase 6: FastAPI API + Streaming - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-04-02
**Phase:** 06-fastapi-api-streaming
**Areas discussed:** SSE 流式事件设计, 会话与多轮对话设计, POST /agents YAML 上传格式, 服务启动/Agent 初始化策略, 错误响应格式, CORS 配置, GET /agents/{id} 单个详情, SSE 断开处理

---

## SSE 流式事件设计

| Option | Description | Selected |
|--------|-------------|----------|
| Step 事件流 | 每完成一个 reasoning step 发一个事件，用 astream_events() 过滤。用户能看到实时进度。 | ✓ |
| 伪流式：完成后按 token 分发 | 全部等 arun() 完成，再把最终答案逐 token 推送。假流式，实际延迟不变。 | |
| Token + Step 双流 | 同时流出 LLM token + step 完成事件。最佳体验但实现复杂度高一倍。 | |

**User's choice:** Step 事件流
**Notes:** 推荐选项，实现相对简单且用户能实时看到每步进度。

---

### SSE 事件类型

| Option | Description | Selected |
|--------|-------------|----------|
| step / done 两种 | step 完成时发 step 事件，全部完成发 done 事件。简洁，事件类型少。 | ✓ |
| step_start / step_done / done / error 四种 | 额外的 step_start 让 UI 显示加载动画。Phase 7 体验更流畅。 | |
| 仅 done 事件 | 最简单，但实质上不是真流式。 | |

**User's choice:** step + done 两种
**Notes:** v1 足够，Phase 7 如需 step_start 可再扩展。

---

## 会话与多轮对话设计

### 请求体格式

| Option | Description | Selected |
|--------|-------------|----------|
| 仅发新消息 + session_id | { message, session_id }，服务端用 checkpointer 管理历史。 | ✓ |
| 客户端带完整历史 | { messages: [...] }，服务端无状态。与 checkpointer 价值冲突。 | |

**User's choice:** 仅发新消息 + session_id

### session_id 归属

| Option | Description | Selected |
|--------|-------------|----------|
| 服务端生成，done 事件返回 | 首次调用不传，done 事件中拿到 session_id，后续带上。 | ✓ |
| 客户端生成，每次带上 | 客户端负责生成 UUID，每次请求都带上。 | |

**User's choice:** 服务端生成，done 事件返回

---

## POST /agents YAML 上传格式

| Option | Description | Selected |
|--------|-------------|----------|
| JSON 包裹 yaml_content 字段 | { "yaml_content": "..." }，标准 JSON API 风格。 | ✓ |
| 纯文本 YAML body | Content-Type: application/yaml，直觉直观但非 FastAPI 标准。 | |
| multipart 文件上传 | 适合 UI 文件拖拽，但 curl 测试繁琐。 | |

**User's choice:** JSON 包裹 yaml_content (推荐)

### agent_id 冲突处理

| Option | Description | Selected |
|--------|-------------|----------|
| 409 冲突错误 | agent_id 已存在时返回 409 Conflict。干净、可预期。 | ✓ |
| 静默覆盖 | 幂等操作，适合 CI/CD。 | |

**User's choice:** 409 冲突错误

---

## 服务启动 / Agent 初始化策略

### 启动时自动扫描

| Option | Description | Selected |
|--------|-------------|----------|
| 自动扫描 agents/ 目录 | lifespan 事件中调用 registry.scan_dir()，AGENTS_DIR 可配置。 | ✓ |
| 空启动，依赖 POST /agents | 完全控制，但启动后 GET /agents 返回空列表。 | |

**User's choice:** 自动扫描 agents/ 目录

### DELETE 端点

| Option | Description | Selected |
|--------|-------------|----------|
| Phase 6 包含 DELETE | 实现完整 CRUD，AgentRegistry.unregister() 已存在。 | ✓ |
| Phase 7 再做 | 精简 Phase 6 范围。 | |

**User's choice:** Phase 6 包含 DELETE

---

## 错误响应格式

| Option | Description | Selected |
|--------|-------------|----------|
| { error: { code, message, details } } | 统一结构，客户端可靠 code 字段编程处理。 | ✓ |
| FastAPI 默认 { detail: "..." } | 零配置，但不如自定义结构清晰。 | |

**User's choice:** { error: { code, message, details } }

---

## CORS 配置

| Option | Description | Selected |
|--------|-------------|----------|
| Phase 6 加 CORS，开发模式 allow * | 现在加好，Phase 7 React UI 直接可用。 | ✓ |
| Phase 7 再加 | 推迟，测试期 curl 够用。 | |

**User's choice:** Phase 6 加 CORS，开发模式 allow *

---

## GET /agents/{id} 单个详情

| Option | Description | Selected |
|--------|-------------|----------|
| Phase 6 包含 | 返回完整 AgentDefinition，Phase 7 编辑时可回填。 | ✓ |
| Phase 7 再做 | GET /agents 列表已有，单个详情不急。 | |

**User's choice:** Phase 6 包含

---

## SSE 断开处理

| Option | Description | Selected |
|--------|-------------|----------|
| arun() 总是运行到完成 | 客户端断开不影响执行，结果丢弃。实现最简单，v1 单用户足够。 | ✓ |
| 客户端断开就中断 arun() | 需在 LangGraph 图执行中插入取消逻辑，v1 复杂度不值得。 | |

**User's choice:** arun() 总是运行到完成

---

## Claude's Discretion

- SSE 适配方式：是新增 `AgentRuntime.astream()` 方法还是在端点内直接用 `graph.astream_events()`
- Pydantic 请求/响应 schema 命名
- FastAPI 模块组织（单文件 vs routers/ 目录）
- uvicorn 启动脚本位置

## Deferred Ideas

- LLM token 流（打字机效果）— v2
- 客户端断开时中断 arun() — v2 高并发场景
- Session 历史查询端点 — Phase 7
- 静态文件服务（React build）— Phase 7
- 生产级 CORS 来源收紧 — Phase 7
