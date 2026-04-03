# Project Retrospective

*A living document updated after each milestone. Lessons feed forward into future planning.*

## Milestone: v1.0 — MVP

**Shipped:** 2026-04-03
**Phases:** 7 | **Plans:** 27 | **Tasks:** 40

### What Was Built

- YAML 驱动的 Agent 配置系统（AgentDefinition Pydantic 模型，严格 schema 校验，SCHEMA.md 文档）
- 4 个 LLM Provider 工厂（Anthropic / OpenAI / Gemini / Ollama），单 YAML 字段切换，swap invariant 测试覆盖
- LangGraph ReAct 运行时（reason_node + tool_node + ToolRegistry + StepLog 可观测），calculator/echo 内置工具
- mem0 记忆系统（persistent/session_only/none 三档，token 预算保护，agent_id 隔离）
- AgentFactory + SQLite checkpointer 会话管理（multi-turn session 追踪）
- FastAPI REST + SSE 流式 API（全套 CRUD + 实时 streaming chat，/docs 自动 OpenAPI 文档）
- React 19 + Vite 8 + Tailwind 4 + shadcn/ui 管理界面（sidebar + chat 流式 + history + memory 管理）

### What Worked

- **严格 TDD（Wave 0 RED → Wave 1 GREEN）模式**：每个阶段先写失败测试，再实现，避免了大量回溯调试
- **phase 间契约设计**：每个 phase 的 provides/requires 明确记录，下游 phase 从不猜测上游接口
- **StateGraph + AgentDefinition 分离**：LangGraph 图结构与 YAML 配置完全解耦，使得 Agent 工厂模式水到渠成
- **FastAPI StaticFiles 作为单服务器策略**：前端 build 文件由后端直接 serve，v1 零 CORS 配置

### What Was Inefficient

- **Phase 5 ROADMAP.md 未标记完成**（roadmap_complete: false）：commit 节奏与 roadmap 更新节奏脱节，导致 gsd-tools 误报状态
- **mypy/ruff ARM64 macOS wheel 下载失败**：每次 `uv sync --group dev` 尝试都超时，测试工具链不完整，只能依赖 pytest
- **v1.0 审计发现 POST /agents/ 响应格式缺陷**：1 行代码修复，但本应在 Phase 6 API 集成测试中就发现——测试只检查了 `agent_id` 字段

### Patterns Established

- `tests/api/test_agents.py::test_register_agent` 应断言完整的 AgentSummary 字段（不仅是 `agent_id`），作为 API 契约测试
- Provider 测试使用 `patch.object(ProviderClass, '_generate')` stub，保留 `isinstance(llm, BaseChatModel)` 语义
- `AgentSummary`-shaped JSON 是 POST /agents/ 和 GET /agents/ 的统一返回格式——保持一致

### Key Lessons

1. **集成测试应覆盖完整响应 shape，而非仅验证状态码**：POST /agents/ 测试只检查 agent_id，导致 UI badge undefined 问题直到里程碑审计才发现
2. **每个 phase 结束时立即更新 ROADMAP.md checkboxes**：与 STATE.md 同步更新，避免 gsd-tools 状态误报
3. **ARM64 macOS 的 Python 工具 wheel 问题需要在项目初始化时解决**（或切换到 Rosetta 环境），否则 mypy/ruff 缺失影响整个 v1 代码质量
4. **前端 SSE 解析不应依赖字段名猜测**：用事件类型（`event: step` / `event: done` / `event: error`）而非字段存在性来判断事件类型

### Cost Observations

- Model mix: 主要 sonnet（实现阶段）+ opus（架构决策和复杂调试）
- Notable: Wave 0 RED state 建立成本高，但显著减少了后期调试时间

---

## Cross-Milestone Trends

### Process Evolution

| Milestone | Phases | Plans | Key Change |
|-----------|--------|-------|------------|
| v1.0 | 7 | 27 | 首次建立 TDD Wave 0→1 节奏，phase 间契约文档化 |

### Cumulative Quality

| Milestone | Tests | Zero-Dep Additions |
|-----------|-------|-------------------|
| v1.0 | 116 Python | AgentDefinition, ToolRegistry, StepLog — 全自建，无 provider-specific 依赖 |

### Top Lessons (Verified Across Milestones)

1. 集成测试需覆盖完整响应 shape，状态码不足以证明 API 契约正确
2. 严格 TDD 前置成本在复杂多 phase 项目中收益明显：减少回溯，增加信心
