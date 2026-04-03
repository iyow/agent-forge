# Phase 5: Agent Factory + Session Manager - Discussion Log

> **仅供审计。** 不作为研究、规划或执行 Agent 的输入。
> 决策已捕获在 CONTEXT.md 中——本日志保留讨论过程中考虑的备选方案。

**Date:** 2026-04-02
**Phase:** 05-agent-factory-session-manager
**Areas discussed:** Factory API 形状, 会话 ID 所有权, Registry 初始化, Checkpointer 存储

---

## Factory API 形状

| Option | Description | Selected |
|--------|-------------|----------|
| 返回 AgentRuntime（薄工厂） | build() 返回现有 AgentRuntime 类型，不引入新包装类 | ✓ |
| 返回 Agent 包装类 | build() 返回新的不透明 Agent 类，隐藏 AgentRuntime | |

**User's choice:** 返回 AgentRuntime（推荐）

| Option | Description | Selected |
|--------|-------------|----------|
| 传 yaml 路径 | build("agents/echo.yaml") 接受完整文件路径 | ✓ |
| 传 agent_id 名称 | build("echo_agent") 内部查找对应 YAML | |
| 两种都支持 | build(yaml_path) + build_from_name(agent_id) | |

**User's choice:** 传 yaml 路径

| Option | Description | Selected |
|--------|-------------|----------|
| 每次新建 | build() 每次调用创建新 AgentRuntime 实例 | ✓ |
| 按路径缓存 | 相同路径第二次调用返回同一对象 | |

**User's choice:** 每次新建

| Option | Description | Selected |
|--------|-------------|----------|
| 静态方法 | AgentFactory.build(yaml_path)，不需实例化 | ✓ |
| 实例方法 | agent_factory = AgentFactory(); runtime = agent_factory.build(yaml_path) | |

**User's choice:** 静态方法

| Option | Description | Selected |
|--------|-------------|----------|
| 主动抛出 ValueError / ValidationError | YAML 加载失败时抛异常，附具体错误信息 | ✓ |
| 返回 None 表示失败 | 调用方需要 None 检查 | |

**User's choice:** 主动抛出 ValueError / ValidationError

---

## 会话 ID 所有权

| Option | Description | Selected |
|--------|-------------|----------|
| arun() 接受 session_id 参数 | 最直接，Phase 6 REST API 将客户端传来的 session_id 转发给 arun() | ✓ |
| 新建 SessionManager 类 | 独立类管理 session 分配，AgentRuntime 不感知 session_id | |
| Runtime 自持有 session | 每个 AgentRuntime 实例等于一个会话，不暴露 session_id | |

**User's choice:** arun() 接受 session_id 参数

| Option | Description | Selected |
|--------|-------------|----------|
| 不传则自动生成 UUID4 | session_id 可选，不传则每次生成新会话 | ✓ |
| session_id 必传，不传抛异常 | Phase 6 必须显式管理所有会话 ID | |

**User's choice:** 不传则自动生成

| Option | Description | Selected |
|--------|-------------|----------|
| arun() 返回 (str, list[StepLog], session_id) | 明确暴露 session_id，Phase 6 可放入 API 响应 | ✓ |
| arun() 返回 (str, list[StepLog])，不变 | session_id 隐藏在 LangGraph config 里 | |

**User's choice:** arun() 返回 (str, list[StepLog], session_id)

| Option | Description | Selected |
|--------|-------------|----------|
| session_id 就是 LangGraph thread_id | arun() 直接用 session_id 作为 config["configurable"]["thread_id"] | ✓ |
| 内部维护映射表 | 额外一层间接层，无明显收益 | |

**User's choice:** session_id 就是 LangGraph thread_id

---

## Registry 初始化

用户提问：哪种方案更扩展更合适？

**分析提供：** Phase 6 成功标准明确要求 "POST /agents 不重启服务器即可注册新 Agent"，因此 Registry 必须支持运行时动态注册（显式 register()）。自动扫描只是在循环调用 register()，两种方案并不互斥。

| Option | Description | Selected |
|--------|-------------|----------|
| 扫描 agents/ 目录 | 启动时自动扫描，适合文件系统统一管理 | |
| 显式 register() 调用 | 完全控制，支持动态注册 | |
| 同时支持两种 | scan_dir() + register() 双接口，满足 Phase 6 需求 | ✓ |

**User's choice:** 同时支持两种（经分析后确认）

| Option | Description | Selected |
|--------|-------------|----------|
| Registry 只存 AgentDefinition，不创建 Runtime | 纯元数据存储，Runtime 按需由 Factory 创建 | ✓ |
| Registry 存 AgentRuntime 实例 | 预先创建，首次请求无等待，但 Registry 与 Runtime 耦合 | |

**User's choice:** Registry 只存 AgentDefinition，不创建 Runtime

| Option | Description | Selected |
|--------|-------------|----------|
| 全局单例 | 整个应用共享一个 Registry，Phase 6 直接导入 | ✓ |
| 实例化 | 多租户测试隔离用，v1 不需要 | |

**User's choice:** 全局单例

**关于 list_all() 返回类型：** 用户不确定，Claude 提供分析后确认：

| Option | Description | Selected |
|--------|-------------|----------|
| 返回 AgentDefinition 列表（推荐） | 不引入新类型，Pydantic 直接序列化 | ✓ |
| 新建 AgentSummary | 更强隔离性，适合 v2+ | |

**User's choice:** 返回 AgentDefinition（推荐）

---

## Checkpointer 存储

用户提问：有什么好的建议？

**Claude 分析提供：** LangGraph 通过 thread_id 隔离会话状态，即使共享 DB 也不会混数据。单文件更易备份和调试，是 langgraph-checkpoint-sqlite 官方推荐方案。

| Option | Description | Selected |
|--------|-------------|----------|
| 共享单一 DB 文件（.checkpoints/agents.db，可配置） | 零配置，LangGraph thread_id 已隔离，可通过 CHECKPOINTS_DB_PATH 覆盖路径 | ✓ |
| 每个 Agent 独立 DB 文件 | 物理隔离强，但路径管理复杂，v1 不需要 | |

**User's choice:** 共享 .checkpoints/agents.db，可配置

**AsyncSqliteSaver 生命周期管理：** 交由 Claude 决定（实现细节）。

---

## Claude's Discretion

- `AsyncSqliteSaver` 具体初始化模式（全局单例 vs `async with` 上下文管理器）
- `AgentRuntime` 接受可选 `checkpointer` 参数用于测试注入
- `.checkpoints/` 目录自动创建
- `session_id` 自动生成的具体实现

## Deferred Ideas

- `SessionManager` 独立类——v1 直接用 `arun(session_id=...)` 即可
- 每 Agent 独立 SQLite 文件——v2 多租户场景
- `AgentRegistry.watch_dir()` 热重载——v2+
- `top_k` YAML 可配置——Phase 6+
