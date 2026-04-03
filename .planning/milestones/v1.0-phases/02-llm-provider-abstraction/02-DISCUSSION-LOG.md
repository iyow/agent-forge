# Phase 2: LLM Provider Abstraction - Discussion Log

**Date:** 2026-04-01
**Phase:** 02-llm-provider-abstraction

## Gray Areas Discussed

### 1. Provider 范围
**问题：** Phase 2 实现哪些 provider？是否包含 Google/Ollama？

**讨论：** 考虑到 v1 范围和 Phase 2 验证需求，最小可证明的 swap invariant 需要 ≥2 provider。Google/Ollama 可以等 Phase 3 或更晚。

**决定：** Anthropic + OpenAI，支持可配置自定义端点（公司代理）。用户明确提出需要 `headers` 支持（如 `X-Corp-Tenant`）。

**YAML 字段（新增到 AgentDefinition）：**
- `base_url: str | None` — 自定义端点 URL
- `api_key_env: str | None` — 环境变量名（不内嵌密钥）
- `headers: dict[str, str] | None` — 自定义 HTTP headers

### 2. CI 测试策略
**问题：** CI 能否调用真实 API？还是需要 mock？

**决定：** Mock stub `BaseChatModel`，无真实 API 调用，无 API key 需求。CI 测试必须验证 Anthropic + OpenAI 两个 provider 都通过同一个 `AgentDefinition`。

### 3. 抽象深度
**问题：** `providers/` 用简单函数还是类层级？

**决定：** 类层级（方案 B）。`BaseLLMProvider(ABC)` + `AnthropicProvider` + `OpenAIProvider`，自定义端点逻辑放在类里比函数参数更干净。

### 4. LangGraph 集成深度
**问题：** Phase 2 是否需要建 LangGraph 节点来验证不变量？

**决定：** 只验证 `.invoke()`（方案 A）。`AgentState` 定义属于 Phase 3，`langchain-*` 包本身保证 `BaseChatModel` 与 LangGraph 兼容。

## 范围变更

Phase 2 需要 **back-patch Phase 1 的 `AgentDefinition`**，增加三个可选字段：
- `base_url`, `api_key_env`, `headers`
- 向后兼容——已有 YAML 不受影响

## 未进入 CONTEXT.md 的想法

- `api_key` 内联到 YAML 中：讨论后拒绝，必须用 env var 引用避免密钥泄露
- Ollama provider：推迟
- Google provider：推迟
