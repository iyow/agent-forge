# Phase 1: Config Foundation - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-04-01
**Phase:** 01-config-foundation
**Areas discussed:** Model 字段格式, Validation 行为, Phase 1 Memory 配置范围, 最小可用 YAML 必填字段

---

## Model 字段格式

| Option | Description | Selected |
|--------|-------------|----------|
| `model: anthropic/claude-opus-4-6` | 单字符串含 provider 前缀，应用自动解析。类似 LiteLLM/OpenRouter 规范。简洁但扩展新 provider 要改解析逻辑。 | ✓ |
| `provider: anthropic` + `model_id: claude-opus-4-6` | 两个独立字段，更明确，更容易做严格 provider 枚举验证。不如前者简洁。 | |
| `model: claude-opus-4-6`（不含前缀） | model 字段保留但只是字符串，provider 通过内部合法列表自动推断。说明文档里写明对应关系。 | |

**User's choice:** `model: anthropic/claude-opus-4-6`
**Notes:** 用户选择了"扁平"格式，具体确认为 provider/model_id 单字符串格式。

---

## Validation 行为

| Option | Description | Selected |
|--------|-------------|----------|
| 严格模式：未知字段报错 / 首错即停 | 第一个错误立刻抛出，开发者需多次运行才能找到所有问题。 | |
| 宽松模式：忽略未知字段 / 首错即停 | 未知字段允许通过（或警告），仍然首错即停。 | |
| 收集全部错误统一抛出 | Pydantic v2 默认行为，一次性暴露所有问题。开发者体验最好。 | ✓ |

**User's choice:** 收集全部错误统一抛出
**Notes:** 用户在初始灰区选择时直接决定了这个方向（"2.收集全部错误统一抛出"）。另外补充决策：未知字段严格拒绝（`extra='forbid'`），防止静默配置错误。

---

## Phase 1 Memory 配置范围

| Option | Description | Selected |
|--------|-------------|----------|
| 最小化：只建 `memory_strategy` 枚举 | Phase 1 一行搞定，Phase 4 来了改 schema。有 breaking change 风险。 | |
| 完整结构：建完整 `memory:` 块 | Phase 1 多建结构，Phase 4 加实现不改 schema。更稳定。 | ✓ |

**User's choice:** 完整结构：`memory:` 块
**Notes:** 用户询问了两种方案的区别后，选择了完整结构。`extraction_model` 和 `embedder` 在 Phase 1 中是 Optional，默认 null，Phase 4 填入。

---

## 最小可用 YAML 必填字段

| Option | Description | Selected |
|--------|-------------|----------|
| `model` 是唯一必填字段 | 一行 YAML 即可创建 Agent。`system_prompt` 有默认值（通用助手），其他字段全有默认。 | ✓ |
| `model` + `system_prompt` 必填 | 强制开发者定义 Agent 个性，否则所有 Agent 行为相同。约 7 行最小 YAML。 | |
| `model` + `system_prompt` + `agent_id` 必填 | `agent_id` 是后续所有组件的键（session 隔离、记忆隔离、API 路由），强制明确更安全。 | |

**User's choice:** `model` 是唯一必填字段
**Notes:** 最简化开发者体验。`agent_id` 从文件名自动生成。

---

## Claude's Discretion

- 项目结构 / 包名：Claude 决定（例如 `src/config/models.py` 或 `eeagentforge/config/`）
- `AgentDefinition` 的加载接口：`@classmethod from_yaml(path)` 还是独立函数 `load_agent_config(path)`
- memory 策略字段名：`memory.strategy`（嵌套）还是顶层 `memory_strategy`，基于 Pydantic 模型结构最优解决定

## Deferred Ideas

None — discussion stayed within phase scope.
