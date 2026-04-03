# Phase 3: Core Agent Runtime - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-04-01
**Phase:** 03-core-agent-runtime
**Areas discussed:** Graph 构建方式, 工具接口设计, 日志与输出契约, 同步 vs 异步执行

---

## Graph 构建方式

| Option | Description | Selected |
|--------|-------------|----------|
| create_react_agent 预置 | 2-3 行起步，LangGraph 官方维护，max_steps 通过 recursion_limit 控制；但中间节点难以 hook，Phase 4 记忆注入需要外层包装 | |
| 手撸 StateGraph 自定义节点 | reason_node + tool_node 完全自定义，max_steps 和日志直接嵌入节点函数，Phase 4 记忆注入直接在 reason_node 开头加几行 | ✓ |

**User's choice:** 手撸 StateGraph（推荐）
**Notes:** 用户在了解两个方案区别后选择 StateGraph。框架项目需要透明可控的节点结构，预置方案适合快速原型而非框架开发。

---

## 工具接口设计

### 注册方式

| Option | Description | Selected |
|--------|-------------|----------|
| A: 函数装饰器 | @registry.tool() 装饰器，自动从函数类型注解推断 schema。最少样板代码，开发者只需写普通函数 | ✓ |
| B: BaseTool 子类 | class MyTool(BaseTool) 继承模式。schema 最强控制，但每个工具需写一个类 | |
| C: 直接注册 LangChain BaseTool | registry.register(LangChain工具实例)，框架不包装。最简单但深度绑定 LangChain API | |

**User's choice:** A: 函数装饰器

### 工具错误处理

| Option | Description | Selected |
|--------|-------------|----------|
| A: 错误作为观察结果返回 | tool_node 捕获异常，转为带 error: prefix 的字符串作为观察返回。符合 ReAct 设计哲学 | ✓ |
| B: Registry 层静默吞噬异常 | ToolRegistry 层捕获异常不传播。agent 不知道工具失败，行为可能不一致 | |
| C: Graph 节点层吸收异常 | agent 图节点捕获异常并输出至日志，然后跳过当前工具调用 | |

**User's choice:** A: 错误作为观察结果返回

---

## 日志与输出契约

### 日志形式

| Option | Description | Selected |
|--------|-------------|----------|
| A: StepLog dataclass + 返回列表 | run() 返回 (final_answer, list[StepLog])。结构化数据，Phase 6 SSE 不需重构 | ✓ |
| B: 日志写入 stdout/logging | print/logging 输出，返回值只有 final answer。最快实现，但 Phase 6 SSE 需要重写日志逻辑 | |
| C: 流式 event iterator | run() 返回 generator 或 async iterator。最灵活但 Phase 3 实现复杂度高 | |

**User's choice:** A: StepLog dataclass + 返回列表

### StepLog 字段

| Option | Description | Selected |
|--------|-------------|----------|
| 6 个字段 | step, reasoning, tool_name, tool_input, observation, timestamp | |
| 3 个字段（最小） | step, tool_name, observation | |
| 包含性能字段 | 6 个基础字段 + token_count, duration_ms | ✓ |

**User's choice:** 方案 1 + 方案 3 合并，全部 8 个字段（step, reasoning, tool_name, tool_input, observation, timestamp, token_count, duration_ms）

---

## 同步 vs 异步执行

| Option | Description | Selected |
|--------|-------------|----------|
| async-first，只提供 arun() | 内部用 LangGraph ainvoke/astream。FastAPI Phase 6 直接 await，不需重写。pytest-asyncio 已安装 | ✓ |
| sync-first，只提供 run() | 用 asyncio.run() 封装。Phase 3 测试更简单，但 Phase 6 高并发下有线程锁风险 | |
| 同时提供 sync + async 两套接口 | 一个是另一个的封装。测试量翻倍 | |

**User's choice:** async-first，只提供 arun()

---

## Claude's Discretion

- `AgentState` TypedDict 字段集（除 messages 和 steps 外 Claude 决定）
- `ToolRegistry` 是单例还是按 agent 实例化
- 内部 LangGraph `MessagesState` vs 自定义 TypedDict
- Phase 3 测试 mock 策略

## Deferred Ideas

- 流式 token-by-token 输出（generator / async iterator）— Phase 6 引入
- Google Gemini / Ollama provider 接入 runtime — Phase 7
- Human-in-the-loop interrupt 支持 — v1 范围外
- sync run() 包装器 — 不提供，调用方用 asyncio.run()
