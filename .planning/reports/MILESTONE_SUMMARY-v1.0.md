# Milestone v1.0 — Project Summary

**Generated:** 2026-04-03
**Purpose:** Team onboarding and project review

---

## 1. Project Overview

**eeAgentForge** 是一个面向开发者的通用 Agent 工厂框架。

**核心价值：** 开发者只需一个 YAML 配置文件，就能从同一套框架中创建任意专业化的 Agent——不需要重写基础设施，只需要描述你想要的 Agent 是什么样的。

**目标用户：** 已熟悉 LLM/ReAct 循环的开发者，希望快速创建多个专业化 Agent（研究 Agent、客服 Agent、编码 Agent 等）而不反复重建基础设施。

**v1 范围定义：** 跑通完整框架 + 至少 1 个专业化 Agent + 管理界面，不追求生产级多租户部署。

**v1 交付成果：** 完整技术栈全部落地 —— YAML 配置系统 → 4 个 LLM 提供商 → LangGraph ReAct 运行时 → mem0 记忆层 → FastAPI SSE API → React Web 管理界面。**116 个测试全部通过。**

---

## 2. Architecture & Technical Decisions

### 核心架构选择

- **Decision:** LangGraph 作为 Agent 编排框架（而非原生 SDK）
  - **Why:** 用户已懂 ReAct，核心问题是配置系统和记忆架构，框架省去重写轮子；LangGraph 的 `StateGraph` + `AsyncSqliteSaver` 提供内置 checkpointing 和 interrupt 能力
  - **Phase:** Init（项目启动决策）

- **Decision:** YAML 配置驱动 Agent 专业化
  - **Why:** 使框架对其他开发者可用，配置文件即 Agent 定义；避免每次新 Agent 都需要改代码
  - **Phase:** Phase 1

- **Decision:** LLM 提供商完全解耦（provider prefix 路由模式）
  - **Why:** 同一 Agent 配置可在不同模型上运行，支持成本/能力权衡；`get_llm(definition)` 工厂函数 + `PROVIDERS` 注册字典，新增提供商只需添加 1 个类 + 1 行注册
  - **Phase:** Phase 2

- **Decision:** mem0 管理长期记忆（而非手写向量存储）
  - **Why:** 自动提取/向量化/召回，开发者专注于记忆策略（`none/session_only/persistent`）而非实现；mem0 1.0.x + ChromaDB 本地运行，零基础设施
  - **Phase:** Phase 4

- **Decision:** Factory 模式延后到 Phase 5 提取（而非预先设计）
  - **Why:** 必须先在 Phase 2–4 观察到真实变化，再提取抽象，避免过度设计
  - **Phase:** Init

- **Decision:** v1 包含管理 Web UI
  - **Why:** 框架的可用性需要一个界面来证明，纯 API 不足以展示"工厂"能力
  - **Phase:** Phase 7

### 关键实现细节

- **AgentDefinition** 是 Pydantic v2 模型，YAML 通过 `yaml.safe_load()` + `model_validate()` 载入，严格拒绝未知字段（`extra='forbid'`）
- **provider prefix 格式**：`anthropic/claude-opus-4-6`、`openai/gpt-4o`、`google/gemini-1.5-pro`、`ollama/llama3`
- **LangGraph AgentState** 使用 `TypedDict`（非 dict 子类），硬上限 12 个字段
- **session_id = LangGraph thread_id**，`AsyncSqliteSaver` 持久化到 `.checkpoints/agents.db`
- **SSE 流式响应**：`astream_events(version='v2')` 过滤 `on_chain_end` 事件，逐步推送 `StepLog`；前端用 `fetch() + ReadableStream`（不用 `EventSource`，因为 POST 需要 body）
- **React 前端 build** 由 FastAPI `StaticFiles` 静态托管，catch-all 路由必须在所有 `include_router()` 之后挂载

---

## 3. Phases Delivered

| Phase | Name | Status | One-Liner |
|-------|------|--------|-----------|
| 1 | Config Foundation | ✅ Complete | `AgentDefinition` Pydantic 合约 + YAML 验证层，所有下游组件的数据契约基础 |
| 2 | LLM Provider Abstraction | ✅ Complete | `get_llm()` 工厂 + Anthropic/OpenAI 提供商，`model:` 字段换一行即换提供商 |
| 3 | Core Agent Runtime | ✅ Complete | LangGraph ReAct 循环、ToolRegistry、echo/calculator 内置工具、61 个测试通过 |
| 4 | Memory Integration | ✅ Complete | mem0 persistent 记忆注入 reason_node，token 预算截断，记忆按 agent_id 隔离 |
| 5 | Agent Factory + Session Manager | ✅ Complete | `AgentFactory.build(yaml_path)`、`AgentRegistry` 全局单例、SQLite checkpointer |
| 6 | FastAPI API + Streaming | ✅ Complete | 6 个 REST 端点、SSE 流式 chat、自动 OpenAPI 文档，92 个测试通过 |
| 7 | Additional Providers + Web UI | ✅ Complete | GeminiProvider + OllamaProvider、React 管理界面（侧边栏/聊天/历史/记忆），116 个测试通过 |

---

## 4. Requirements Coverage

### CONFIG — Agent 配置系统（6/6）
- ✅ **CONFIG-01**: YAML 文件定义 Agent（人格、模型、工具集、记忆策略）— Phase 1
- ✅ **CONFIG-02**: 加载时验证 schema，无效配置输出清晰错误信息 — Phase 1
- ✅ **CONFIG-03**: YAML schema 字段说明文档（`docs/SCHEMA.md`）— Phase 1
- ✅ **CONFIG-04**: YAML 中指定任意已注册 LLM 模型 — Phase 1
- ✅ **CONFIG-05**: YAML 中指定工具白名单 — Phase 1
- ✅ **CONFIG-06**: YAML 中配置记忆策略（`none/session_only/persistent`）— Phase 1

### RUNTIME — Agent 运行时（5/5）
- ✅ **RUNTIME-01**: ReAct 循环（推理 → 工具调用 → 观察 → 推理）— Phase 3
- ✅ **RUNTIME-02**: `max_steps` 限制防止无限循环 — Phase 3
- ✅ **RUNTIME-03**: 工具失败时优雅处理，继续执行不崩溃 — Phase 3
- ✅ **RUNTIME-04**: 结构化输出（`output_schema` YAML 字段）— Phase 3
- ✅ **RUNTIME-05**: 执行日志（每步推理、工具调用、观察）— Phase 3

### TOOLS — 工具注册表（3/3）
- ✅ **TOOLS-01**: 全局 `ToolRegistry`，支持自定义工具注册 — Phase 3
- ✅ **TOOLS-02**: 内置工具：`echo`、`calculator`（AST 白名单安全求值）— Phase 3
- ✅ **TOOLS-03**: 标准工具接口（名称、描述、输入 schema、execute）— Phase 3

### LLM — 多模型支持（4/4）
- ✅ **LLM-01**: 支持 Claude / OpenAI GPT / Gemini / Ollama — Phase 2 + Phase 7
- ✅ **LLM-02**: 换提供商只改 YAML `model:` 字段 — Phase 2
- ✅ **LLM-03**: 同一 AgentDefinition 跨 ≥2 个提供商测试通过 — Phase 2
- ✅ **LLM-04**: 提供商工具调用格式差异由框架内部统一处理 — Phase 2

### MEMORY — 记忆系统（5/5）
- ✅ **MEMORY-01**: 单次对话完整对话历史（短期记忆）— Phase 4
- ✅ **MEMORY-02**: `persistent` Agent 跨会话检索历史相关记忆 — Phase 4
- ✅ **MEMORY-03**: 记忆注入时控制 token 预算（`TOP_K=5`）— Phase 4
- ✅ **MEMORY-04**: 记忆按 `agent_id` 隔离 — Phase 4
- ✅ **MEMORY-05**: `none` Agent 无任何记忆注入 — Phase 4

### API — 服务接口（5/5）
- ✅ **API-01**: `POST /agents/{agent_id}/chat` — Phase 6
- ✅ **API-02**: `GET /agents` 列出所有 Agent — Phase 6
- ✅ **API-03**: `POST /agents` 动态注册新 Agent — Phase 6
- ✅ **API-04**: SSE 流式响应 — Phase 6
- ✅ **API-05**: 自动生成 OpenAPI 文档 (`/docs`) — Phase 6

### UI — 管理界面（6/6）
- ✅ **UI-01**: Agent 列表（名称、模型、工具数、记忆策略）— Phase 7
- ✅ **UI-02**: 创建新 Agent（YAML 配置粘贴）— Phase 7
- ✅ **UI-03**: 删除 Agent（AlertDialog 二次确认）— Phase 7
- ✅ **UI-04**: Agent 对话测试界面（SSE 流式展示）— Phase 7
- ✅ **UI-05**: 查看历史对话记录 — Phase 7
- ✅ **UI-06**: 查看 Agent 长期记忆内容 — Phase 7

**v1 需求完成率：33/33（100%）** ✅

额外交付：**LLM-V2-01**（Gemini 支持）— 原定 v2 需求，随 Phase 7 提前交付。

---

## 5. Key Decisions Log

| ID | Decision | Phase | Rationale |
|----|----------|-------|-----------|
| D-01 | `model` 字段用 provider prefix 格式（如 `anthropic/claude-opus-4-6`）| Phase 1 | 单字段同时表达提供商和模型名；工厂通过 prefix 路由，无 if/elif 链 |
| D-02 | Pydantic `extra='forbid'` 严格拒绝未知 YAML 字段 | Phase 1 | 防止静默配置错误（typo 字段被忽略而不是报错）|
| D-03 | `BaseLLMProvider` ABC + `PROVIDERS` 注册字典 | Phase 2 | 新增提供商 = 1 个新类 + 1 行注册，不修改已有代码 |
| D-04 | `AgentState` 使用 `TypedDict`（非 dict 子类）| Phase 3 | LangGraph 兼容格式；`__annotations__` 正确支持 |
| D-05 | calculator 工具使用 AST 白名单（非字符串处理）| Phase 3 | 安全性：非数学表达式在 parse 阶段被拒绝，而非运行时 |
| D-06 | `get_memory()` 懒加载模式 | Phase 4 | `none` 策略 Agent 永不加载 mem0，避免不必要的依赖初始化 |
| D-07 | `session_id = LangGraph thread_id`，arun() 返回三元组 | Phase 5 | 同一 session_id 再次调用 arun() 即续上对话历史；Phase 6 直接在响应中返回给客户端 |
| D-08 | `AsyncSqliteSaver` 全局单例（进程生命周期内持开）| Phase 5 | 避免 asynccontextmanager close 陷阱；测试通过 `MemorySaver` 注入绕过 |
| D-09 | `astream_events(version='v2')` 过滤 `on_chain_end` | Phase 6 | LangGraph 1.x 标准方式；逐步推送 StepLog，前端实时渲染 |
| D-10 | StaticFiles catch-all 必须在所有 router 之后挂载 | Phase 7 | `"/"` 匹配会遮蔽所有之前注册的路由 |
| D-11 | 前端 SSE 用 `fetch() + ReadableStream` 而非 `EventSource` | Phase 7 | `EventSource` 仅支持 GET，chat 端点是 POST（需要 body）|
| D-12 | Vite 8（非 v6）+ shadcn 4.x | Phase 7 | `npm create vite@latest` 解析到 CLI 9.0.3 / Vite 8；shadcn 4.x 使用 `@base-ui/react` 替代部分 Radix UI 组件 |

---

## 6. Tech Debt & Deferred Items

### 已知技术债

| 项目 | 位置 | 严重性 | 说明 |
|------|------|--------|------|
| StepLog 反序列化警告 | Phase 5 checkpoint restore | Low | `MemorySaver` 从 checkpoint 恢复时产生 warning；功能正确，不影响行为。修复：将 `StepLog` 加入 `allowed_msgpack_modules` |
| SSE 客户端断连后 arun() 继续运行 | Phase 6 | Low | v1 单用户场景无需中断逻辑；v2 多用户时需要 cancel token 机制 |
| mypy 和 ruff 未安装 | dev dependencies | Low | macOS ARM64 网络超时导致 wheel 下载失败；需要网络可用时 `cd eeagentforge && uv sync --group dev` |

### 延期到 v2 的功能

| 功能 | 原因 |
|------|------|
| `top_k` YAML 配置化（记忆召回条数）| Phase 4 时作为 `TOP_K=5` 模块常量；Phase 6+ 可折入配置 |
| Qdrant 生产向量存储 | v1 ChromaDB 本地文件；多用户并发时升级 |
| Redis 会话存储 | v1 SQLite 零基础设施；并发场景升级 |
| 用户认证 / 多租户 | v1 单用户设计约束 |
| 多 Agent 协作（COLLAB-01/02）| v2 需求 |
| LLM token 级流式（当前是 step 级）| v1 per-step 已满足需求；per-token 是增强 |
| Azure OpenAI 支持（LLM-V2-02）| v2 需求 |

---

## 7. Getting Started

### 运行项目

```bash
# 1. 进入项目目录
cd eeagentforge

# 2. 安装依赖（需要 Python 3.11+, uv 已安装）
uv sync

# 3. 设置环境变量（至少一个 provider 的 API Key）
export ANTHROPIC_API_KEY=sk-ant-...
# export OPENAI_API_KEY=sk-proj-...
# export GOOGLE_API_KEY=...
# Ollama: 本地启动 ollama 服务即可，无需 key

# 4. 启动 API + Web UI
uv run uvicorn eeagentforge.api.main:app --reload

# 5. 打开浏览器
open http://localhost:8000
```

### 运行测试

```bash
cd eeagentforge
uv run pytest -q        # 全部 116 个测试
uv run pytest tests/api/ -q   # 仅 API 层测试
```

### 创建新 Agent

在 `eeagentforge/agents/` 目录创建 YAML 文件：

```yaml
# agents/my-agent.yaml
model: anthropic/claude-opus-4-6
name: My Custom Agent
system_prompt: |
  You are a specialist in ...
tools: [calculator]
memory:
  strategy: persistent
max_steps: 20
```

服务启动时自动加载，或通过 `POST /agents` API 动态注册。

### 关键目录

```
eeagentforge/
├── eeagentforge/
│   ├── config/          # AgentDefinition Pydantic 模型，YAML 加载器
│   ├── providers/       # LLM 提供商抽象（Anthropic / OpenAI / Gemini / Ollama）
│   ├── runtime/         # LangGraph ReAct 循环，ToolRegistry，StepLog
│   ├── memory/          # mem0 记忆集成，token 预算管理
│   ├── factory/         # AgentFactory，AgentRegistry，checkpointer
│   ├── api/             # FastAPI 路由，SSE 流式端点
│   └── tools/           # 内置工具（echo, calculator）
├── agents/              # YAML Agent 配置文件（echo-agent, calculator-agent, research-agent）
├── docs/
│   └── SCHEMA.md        # YAML 字段完整文档
├── tests/               # 测试套件（mirrors eeagentforge/ 结构）
└── frontend/            # React 管理界面源码（Vite + Tailwind + shadcn/ui）
```

---

## Stats

- **Timeline:** 2026-04-01 → 2026-04-03（3 天）
- **Phases:** 7 / 7 完成
- **Plans:** 27 / 27 完成
- **Commits:** 129
- **Files changed:** 226 (+46,714 行)
- **Test suite:** 116 tests passing（0 failures）
- **Contributors:** o_xingzhu
- **需求覆盖率:** 33/33 v1 需求（100%），额外交付 1 个 v2 需求（Gemini）
