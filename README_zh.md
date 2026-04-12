# eeAgentForge

一个基于 YAML 配置驱动的通用 **Agent 工厂框架**，基于 LangGraph 构建强大的 ReAct 推理循环。通过声明式配置定义 Agent — 无需编写代码。

[English](./README.md) | 中文

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.135-green.svg)](https://fastapi.tiangolo.com)
[![LangGraph](https://img.shields.io/badge/LangGraph-1.1-purple.svg)](https://langchain-ai.github.io/langgraph/)
[![Tests](https://img.shields.io/badge/tests-116%20passing-brightgreen.svg)](#开发)

## 概述

eeAgentForge 让你通过编写 YAML 配置文件来创建专业 AI Agent。一套框架，无限 Agent 类型 — 研究助手、代码助手、客服机器人等。

**核心价值：** 修改一个 YAML 字段，即可从 Claude 切换到 GPT-4 再切换到 Gemini。无需重写代码，无需改动基础设施。

## 特性

| 特性 | 描述 |
|------|------|
| **YAML 驱动配置** | 在单个 YAML 文件中定义 Agent 人格、工具、记忆策略和模型 |
| **多 Provider LLM 支持** | OpenAI、Anthropic、Google Gemini、Ollama — 一个配置字段切换 Provider |
| **ReAct 推理循环** | 基于 LangGraph 构建，可靠且可观测的 Agent 执行，带步骤日志 |
| **记忆系统** | 三档策略：`none`（无记忆）、`session_only`（会话内存）、`persistent`（向量存储） |
| **工具注册中心** | 可扩展的自定义工具系统，内置 Echo 和 Calculator |
| **会话持久化** | SQLite checkpointer 保障跨请求的状态连续性 |
| **REST API + SSE** | FastAPI 后端，实时流式响应 |
| **现代 Web UI** | React 19 + Vite + Tailwind + shadcn/ui，用于 Agent 管理 |
| **多 Agent 群聊** | 通过 @mention 协调多个 Agent，支持并行/串行/依赖调度 |

## 为什么选择 eeAgentForge？

```
传统方案：
┌─────────────────────────────────────────────────────┐
│  研究 Agent    │ 代码 Agent    │客服 Agent     │
│  ┌─────────────┐   │ ┌───────────┐ │ ┌─────────┐  │
│  │ LangChain   │   │ │ LangChain │ │ │LangChain│  │
│  │ Claude SDK  │   │ │  GPT-4    │ │ │ Gemini  │  │
│  └─────────────┘   │ └───────────┘ │ └─────────┘  │
└─────────────────────────────────────────────────────┘
每个 Agent：不同代码、不同 Provider、难以维护

eeAgentForge 方案：
┌─────────────────────────────────────────────────────┐
│              eeAgentForge 框架                       │
│  ┌─────────────────────────────────────────────┐   │
│  │  agents/research.yaml │ agents/code.yaml     │   │
│  └─────────────────────────────────────────────┘   │
│  ┌─────────────────────────────────────────────┐   │
│  │  Provider: Claude │ GPT-4 │ Gemini │ Ollama  │   │
│  └─────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────┘
同一框架、同一 API、同一 UI — 不同的 YAML 文件
```

## 架构

```
┌─────────────────────────────────────────────────────────────────┐
│                           前端                                    │
│                    React 19 + Vite + Tailwind                    │
│                    http://localhost:8000                          │
└────────────────────────────┬────────────────────────────────────┘
                             │ SSE 流式传输
┌────────────────────────────▼────────────────────────────────────┐
│                        FastAPI 后端                               │
│                   REST API + SSE 流式响应                         │
│                   localhost:8000 /api/v1                          │
├─────────────────────────────────────────────────────────────────┤
│  ┌─────────────────┐    ┌─────────────────┐                     │
│  │  /agents/*      │    │  /groups/*      │                     │
│  │  单 Agent 聊天   │    │  多 Agent 群聊   │                     │
│  └─────────────────┘    └─────────────────┘                     │
└────────────────────────────┬────────────────────────────────────┘
                             │
┌────────────────────────────▼────────────────────────────────────┐
│                      AgentRuntime                                 │
│               LangGraph ReAct 循环                                │
├──────────────┬──────────────┬──────────────┬────────────────────┤
│   Provider   │   Provider   │   Provider   │    Provider        │
│  (Anthropic) │   (OpenAI)   │   (Gemini)   │    (Ollama)       │
├──────────────┴──────────────┴──────────────┴────────────────────┤
│                      工具注册中心                                  │
│                   内置工具 + 自定义工具                             │
├─────────────────────────────────────────────────────────────────┤
│                      记忆层                                       │
│              Mem0ai + Chroma/Qdrant (可选)                        │
└─────────────────────────────────────────────────────────────────┘
```

## 快速开始

### 前置条件

- Python 3.11+
- Node.js 18+
- 你所选 LLM Provider 的 API Key

### 1. 克隆 & 安装

```bash
git clone https://github.com/your-org/eeagentforge.git
cd eeagentforge

# 后端依赖
uv sync

# 前端依赖
cd frontend && npm install && cd ..
```

### 2. 配置环境

创建 `.env` 文件：

```bash
# 必需：至少一个 LLM Provider
ANTHROPIC_API_KEY="sk-ant-..."
OPENAI_API_KEY="sk-..."
GOOGLE_API_KEY="..."
# 或用于本地模型：
# OLLAMA_BASE_URL="http://localhost:11434"
```

### 3. 启动应用

```bash
# 启动后端 + 前端
uv run uvicorn eeagentforge.api.main:app --reload --port 8000
```

访问 `http://localhost:8000` 打开 Web UI。

## Agent 配置

Agent 在 `agents/` 目录下定义为 YAML 文件：

```yaml
# agents/my_agent.yaml
schema_version: "1.0"
agent_id: my-agent
name: 我的助手
model: anthropic/claude-sonnet-4-20250514
system_prompt: |
  你是一个乐于助人的助手，专精于...
tools:
  - echo
  - calculator
max_steps: 25
memory:
  strategy: session_only  # none | session_only | persistent
  vector_store: chroma    # chroma | qdrant (用于 persistent)
```

### 支持的模型

| Provider | 模型前缀 | 示例 |
|----------|----------|------|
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

## 内置工具

### Echo 工具

回显输入文本 — 用于测试。

```yaml
tools:
  - echo
```

### Calculator 工具

安全的数学表达式求值器（基于 AST，无 `eval`）。

```yaml
tools:
  - calculator
```

### 自定义工具

在 `eeagentforge/tools/` 扩展工具注册中心：

```python
from eeagentforge.tools.registry import tool

@tool(name="weather", description="获取城市天气")
def get_weather(city: str) -> str:
    # 你的实现
    return f"{city}的天气是晴天。"
```

## API 参考

### 单 Agent 聊天

**POST** `/api/v1/agents/{agent_id}/chat`

与 Agent 流式对话：

```bash
curl -X POST http://localhost:8000/api/v1/agents/echo-agent/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "你好！", "session_id": null}'
```

**响应 (SSE)：**

```
event: agent_start
data: {"agent_id": "echo-agent", "round": 1}

event: agent_step
data: {"tool_name": "echo", "tool_input": {"text": "你好！"}}

event: agent_done
data: {"answer": "你好！"}

event: round_done
data: {"round": 1}
```

### Agent 管理

| 方法 | 端点 | 描述 |
|------|------|------|
| GET | `/api/v1/agents` | 列出所有已注册的 Agent |
| POST | `/api/v1/agents` | 从 YAML 注册 Agent |
| GET | `/api/v1/agents/{id}` | 获取 Agent 详情 |
| DELETE | `/api/v1/agents/{id}` | 删除 Agent |

注册新 Agent：

```bash
curl -X POST http://localhost:8000/api/v1/agents \
  -H "Content-Type: application/yaml" \
  --data-binary @agents/calculator_agent.yaml
```

### 群聊

**POST** `/api/v1/groups/{group_id}/chat`

多 Agent 对话：

```bash
curl -X POST http://localhost:8000/api/v1/groups/my-group/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "@researcher 查找信息，@coder 实现它", "user_id": "user1"}'
```

**群组管理：**

| 方法 | 端点 | 描述 |
|------|------|------|
| GET | `/api/v1/groups` | 列出所有群组 |
| POST | `/api/v1/groups` | 创建群组 |
| POST | `/api/v1/groups/{id}/members` | 添加 Agent 到群组 |
| DELETE | `/api/v1/groups/{id}` | 删除群组 |

### 记忆策略

| 策略 | 行为 | 适用场景 |
|------|------|----------|
| `none` | 无记忆，每次会话全新开始 | 无状态任务 |
| `session_only` | 会话内内存 | 短对话 |
| `persistent` | 向量存储（Chroma/Qdrant） | 长期知识 |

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

# 格式化代码
uv run ruff format eeagentforge/
```

### 项目结构

```
eeagentforge/
├── api/                    # FastAPI 路由和 schemas
│   ├── main.py            # 应用入口，带生命周期管理
│   ├── routers/           # API 端点处理器
│   ├── schemas.py         # Pydantic 请求/响应模型
│   └── settings.py        # 环境配置
├── config/                # YAML 配置系统
│   ├── models.py         # Pydantic 数据合约
│   ├── loader.py         # YAML 加载和验证
│   └── errors.py         # 人类可读的错误格式化
├── factory/              # Agent 工厂和会话管理
│   ├── agent_registry.py # Agent YAML 注册表
│   ├── factory.py        # AgentRuntime 构建器
│   ├── checkpointer.py   # SQLite 状态持久化
│   └── sessions.py       # 会话追踪
├── groupchat/           # 多 Agent 编排
│   ├── orchestrator.py  # 调度引擎（并行/串行/依赖）
│   ├── models.py        # 群聊数据模型
│   ├── mention.py       # @mention 解析
│   ├── strategy.py      # 接收/可见性策略
│   └── store.py         # 内存消息存储
├── memory/             # Mem0ai 集成
│   └── factory.py      # 记忆工厂（persistent/session_only/none）
├── providers/         # LLM Provider 适配器
│   ├── anthropic.py   # ChatAnthropic 封装
│   ├── openai.py      # ChatOpenAI 封装
│   ├── gemini.py      # ChatGoogleGenerativeAI 封装
│   └── ollama.py      # ChatOllama 封装
├── runtime/          # LangGraph 执行引擎
│   ├── agent.py       # AgentRuntime 公共 API
│   ├── graph.py       # StateGraph 构建
│   ├── nodes.py       # ReAct 循环节点
│   └── state.py       # AgentState + StepLog
└── tools/             # 工具注册中心和内置工具
    ├── registry.py   # @tool 装饰器
    └── builtin/      # echo, calculator

agents/                 # Agent YAML 定义
├── echo_agent.yaml
└── calculator_agent.yaml

frontend/              # React 19 + Vite UI
├── src/
│   ├── components/   # React 组件
│   ├── lib/         # 工具函数
│   └── App.tsx      # 主应用
└── package.json

tests/                  # Pytest 测试套件
├── api/               # API 端点测试
├── config/            # 配置加载测试
├── factory/           # 工厂测试
├── groupchat/         # 群聊测试
├── memory/           # 记忆集成测试
├── providers/        # Provider 适配器测试
├── runtime/          # 运行时测试
└── tools/            # 工具注册中心测试
```

## 路线图

| 版本 | 里程碑 | 状态 |
|------|--------|------|
| v1.0 | MVP — YAML 配置、4 个 LLM Provider、ReAct 运行时、记忆、API、Web UI | ✅ 已发布 |
| v2.0 | Agent 模板、流式输出 schema、多租户 | 规划中 |

## 许可证

MIT
