# eeAgentForge

## What This Is

eeAgentForge 是一个面向开发者的通用 Agent 工厂框架。通过 YAML 配置文件定义 Agent 的人格、工具集、记忆策略和推理模型，同一套核心框架可以派生出研究 Agent、客服 Agent、编码 Agent 等不同专业 Agent。推理核心（LLM）完全解耦，支持自由切换 Claude、OpenAI、Gemini 或本地 Ollama。

## Core Value

开发者只需一个配置文件，就能从同一套框架中创建任意专业化的 Agent——不需要重写基础设施，只需要描述你想要的 Agent 是什么样的。

## Requirements

### Validated

- ✓ YAML 配置系统（定义 Agent 的模型、工具、记忆策略、系统提示）— v1.0 (Phase 1 + Phase 5)
- ✓ LLM 提供商抽象层（Claude / OpenAI / Gemini / Ollama，单 YAML 字段切换）— v1.0 (Phase 2 + Phase 7)
- ✓ 核心 Agent 框架（LangGraph ReAct 循环 + ToolRegistry + StepLog）— v1.0 (Phase 3)
- ✓ 记忆系统（mem0 驱动，persistent/session_only/none 三档，token 预算保护）— v1.0 (Phase 4)
- ✓ Agent 工厂与会话管理（AgentFactory.build + SQLite checkpointer + session_id 追踪）— v1.0 (Phase 5)
- ✓ REST API + SSE 流式响应（FastAPI，全套 CRUD + 实时 streaming chat）— v1.0 (Phase 6)
- ✓ Web 管理界面（React 19 + Vite 8 + Tailwind 4 + shadcn/ui，agent 管理+聊天+历史+记忆）— v1.0 (Phase 7)

### Active

（v1.0 全部核心需求已验证完成。v2 需求在 ROADMAP.md 中定义。）

### Out of Scope

- 生产级多租户 / 用户认证系统 — v1 单用户，聚焦核心框架
- Agent 模板市场 — 社区功能，v2+
- 移动端 App — Web 优先，PWA 路径可行
- 流式多模态输入（语音/图片）— v1 专注文本 Agent
- output_schema via REST API 流式接口 — RUNTIME-04 通过 arun() 可达，REST 流式暂不支持（v2 增强）

## Context

**当前状态（v1.0 shipped，2026-04-03）：**
- Python 代码：~4,800 行（eeagentforge/ 包）
- 前端代码：React 19 + Vite 8 + Tailwind 4 + shadcn/ui
- 测试：116 tests passing（Python 后端）
- 4 个 LLM provider：Anthropic / OpenAI / Gemini / Ollama
- 已知技术债：POST /agents/ 响应格式（已修复），mypy/ruff 未安装（ARM64 wheel 问题）

**架构观察（建设过程中发现）：**
- 用户对 ReAct 循环已有深入理解，不需要从头学基础
- 框架派优于原生 SDK：配置系统设计、记忆注入策略、Agent 专业化边界是核心问题
- LLM 解耦是核心设计原则，不是可选优化——这直接影响配置文件结构和工厂模式设计

## Constraints

- **Tech Stack**: Python + LangGraph + mem0 + FastAPI + Web UI — 已决定，不变
- **LLM 解耦**: 推理核心必须通过配置文件指定，不能硬编码任何特定模型 — 核心设计约束
- **配置驱动**: Agent 的所有特性（人格、工具、记忆、模型）必须通过 YAML 配置定义，不通过代码修改 — 使框架对其他开发者可用
- **v1 范围**: 跑通框架 + 1 个专业 Agent + 管理界面，不追求生产级部署

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| 框架派（LangGraph）over 原生 SDK | 用户已懂 ReAct，核心问题是配置系统和记忆架构，框架省去重写轮子 | ✓ LangGraph StateGraph + AsyncSqliteSaver 稳定运行 |
| mem0 管理记忆 | 自动提取/向量化/召回，让开发者专注于记忆策略而非实现细节 | ✓ mem0ai 1.0.x + ChromaDB，strategy: persistent/session_only/none 三档 |
| YAML 配置驱动 Agent 专业化 | 使框架对其他开发者可用，配置文件即 Agent 定义 | ✓ AgentConfig Pydantic 模型，yaml.safe_load 严格校验 |
| LLM 提供商完全解耦 | 同一 Agent 配置可在不同模型上运行，支持成本/能力权衡 | ✓ 4 个提供商（Anthropic/OpenAI/Gemini/Ollama），PROVIDERS dict 注册，swap invariant 测试通过 |
| v1 包含管理 UI | 框架的可用性需要一个界面来证明，纯 API 不足以展示"工厂"能力 | ✓ React 19 + Vite 8 + Tailwind CSS 4 + shadcn/ui，SSE 流式聊天，历史与记忆管理 |
| langchain-google-genai 4.x (not 2.x) | 统一 google-genai SDK，ChatGoogleGenerativeAI 4.x 接口更干净 | ✓ Gemini 2.0 Flash 通过 provider 测试 |
| GET /agents/ vs POST /agents/ 响应格式对齐 | POST 原返回 definition.model_dump() 缺少 tool_count/memory_strategy，前端 badge 显示 undefined | ✓ 修复返回 AgentSummary 格式，E2E 注册流程完整 |
| Vite 8 + shadcn 4.x | npm create vite@latest 解析到 v8，shadcn 4.x 使用 @base-ui/react scroll-area | ✓ 构建通过，StaticFiles 从后端 serve 前端 |

## Evolution

This document evolves at phase transitions and milestone boundaries.

**After each phase transition** (via `/gsd:transition`):
1. Requirements invalidated? → Move to Out of Scope with reason
2. Requirements validated? → Move to Validated with phase reference
3. New requirements emerged? → Add to Active
4. Decisions to log? → Add to Key Decisions
5. "What This Is" still accurate? → Update if drifted

**After each milestone** (via `/gsd:complete-milestone`):
1. Full review of all sections
2. Core Value check — still the right priority?
3. Audit Out of Scope — reasons still valid?
4. Update Context with current state

---
*Last updated: 2026-04-03 after v1.0 milestone complete — Full stack: YAML config system → 4 LLM providers → ReAct runtime → mem0 memory → FastAPI SSE API → React web UI. 33/33 requirements satisfied, 116 tests passing.*
