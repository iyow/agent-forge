# eeAgentForge

一个基于 YAML 配置驱动的通用 **Agent 工厂框架**，基于 LangGraph 构建强大的 ReAct 推理循环。

[English](./README.md) | 中文

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.135-green.svg)](https://fastapi.tiangolo.com)
[![LangGraph](https://img.shields.io/badge/LangGraph-1.1-purple.svg)](https://langchain-ai.github.io/langgraph/)

## 特性

- **YAML 驱动配置** — 无需代码，声明式定义 Agent
- **多 Provider LLM 支持** — OpenAI、Anthropic、Google Gemini、Ollama
- **ReAct 推理循环** — 基于 LangGraph 的可靠 Agent 执行
- **记忆系统** — 会话内或持久化向量存储（Chroma/Qdrant）
- **内置工具** — 开箱即用的 Echo 和 Calculator
- **工具注册中心** — 可扩展的自定义工具系统
- **会话持久化** — SQLite checkpointer 保证状态连续性
- **REST API** — FastAPI 后端 + SSE 流式响应
- **现代前端** — React 19 + Vite + Tailwind UI

## 架构

```
┌─────────────────────────────────────────────────────────────┐
│                         前端                                 │
│                    (React + Vite)                          │
│                    localhost:5173                          │
└─────────────────────┬───────────────────────────────────────┘
                      │ HTTP/SSE
┌─────────────────────▼───────────────────────────────────────┐
│                    FastAPI 后端                             │
│                   (REST API + SSE)                         │
│                   localhost:8000                           │
└─────────────────────┬───────────────────────────────────────┘
                      │
┌─────────────────────▼───────────────────────────────────────┐
│                    AgentRuntime                             │
│            (LangGraph ReAct 循环)                           │
├──────────┬──────────┬──────────┬──────────┬────────────────┤
│ Provider │ Provider │ Provider │ Provider │   工具          │
│  (OpenAI)│(Anthropic)│ (Gemini) │ (Ollama) │   注册中心     │
└──────────┴──────────┴──────────┴──────────┴────────────────┘
                      │
┌─────────────────────▼───────────────────────────────────────┐
│                    记忆层                                   │
│              (Mem0ai + Chroma/Qdrant)                        │
└─────────────────────────────────────────────────────────────┘
```

## 快速开始

### 前置条件

- Python 3.11+
- Node.js 18+
- 目标 LLM Provider 的 API Key

### 后端安装

```bash
# 安装依赖
uv sync

# 设置环境变量
export ANTHROPIC_API_KEY="sk-ant-..."   # Anthropic 模型
export OPENAI_API_KEY="sk-..."         # OpenAI 模型
# 或使用 .env 文件

# 启动 API 服务
uv run uvicorn eeagentforge.api.main:app --reload --port 8000
```

### 前端安装

```bash
cd frontend
npm install
npm run dev
```

访问 `http://localhost:5173` 使用 Web UI。

## Agent 配置

Agent 在 `agents/` 目录下定义为 YAML 文件：

```yaml
# agents/my_agent.yaml
schema_version: "1.0"
agent_id: my-agent
name: 我的助手
model: anthropic/claude-sonnet-4-20250514
system_prompt: |
  你是一个乐于助人的助手...
tools:
  - echo
  - calculator
max_steps: 25
memory:
  strategy: session_only  # none | session_only | persistent
  vector_store: chroma    # chroma | qdrant
```

### 支持的模型

| Provider | 前缀 | 示例 |
|----------|------|------|
| Anthropic | `anthropic/` | `anthropic/claude-opus-4-6` |
| OpenAI | `openai/` | `openai/gpt-4o` |
| Google | `google/` | `google/gemini-2.0-flash` |
| Ollama | `ollama/` | `ollama/llama3` |

### 自定义端点

支持公司代理或自托管模型：

```yaml
model: openai/custom-model
base_url: https://company.internal/v1
api_key_env: COMPANY_API_KEY
headers:
  X-Corp-Tenant: team-a
```

## API 参考

### POST /api/v1/agents/{agent_id}/chat

与 Agent 流式对话：

```bash
curl -X POST http://localhost:8000/api/v1/agents/echo-agent/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "你好，世界！", "session_id": null}' \
  --no-buffer
```

### POST /api/v1/agents

从 YAML 注册新 Agent：

```bash
curl -X POST http://localhost:8000/api/v1/agents \
  -H "Content-Type: application/yaml" \
  --data-binary @agents/calculator_agent.yaml
```

### GET /api/v1/agents

列出所有已注册的 Agent：

```bash
curl http://localhost:8000/api/v1/agents
```

## 记忆策略

| 策略 | 说明 |
|------|------|
| `none` | 无记忆，每次会话全新开始 |
| `session_only` | 仅会话内内存 |
| `persistent` | 向量存储（Chroma/Qdrant），跨会话持久化 |

## 开发

### 运行测试

```bash
uv run pytest
```

### 代码质量

```bash
# 类型检查
uv run mypy eeagentforge/

# 代码检查
uv run ruff check eeagentforge/
```

### 项目结构

```
eeagentforge/
├── api/              # FastAPI 路由和 schemas
├── config/           # Pydantic 模型和加载器
├── factory/         # Agent 注册和会话管理
├── memory/          # Mem0ai 集成
├── providers/       # LLM Provider 适配器
├── runtime/        # LangGraph 执行引擎
└── tools/          # 工具注册和内置工具

agents/              # Agent YAML 定义
frontend/            # React + Vite 前端
tests/               # Pytest 测试套件
```

## 许可证

MIT
