# Multi-Agent Group Chat Design

## Overview

为 eeAgentForge 框架新增**多 Agent 群聊协同**功能，允许多个 Agent 在同一个 session 中沟通协作。支持用户在群聊中与多个 Agent 交互，也支持 Agent 之间自主通信完成子任务。

### Goals

1. **群聊对话** — 用户在一个聊天室中同时与多个 Agent 交流，可 @mention 特定 Agent
2. **Agent 协作** — Agent 之间可自主通信（通过 @mention 或编排器调度），形成协作链
3. **消息策略** — 每个 Agent 可配置消息接收规则（all / mention_only / keyword / none）
4. **灵活调度** — 支持并行、串行、依赖三种回复调度模式
5. **零侵入** — 不修改现有核心模块（runtime、factory、providers），作为独立模块叠加

### Non-Goals

- 不实现 Agent 之间的直接函数调用（Agent A 调用 Agent B 的 tool）
- 不实现跨群聊的 Agent 状态共享
- 不支持 YAML 模板定义群聊（纯 API 动态创建）
- 不实现前端 UI（本期只做后端 API）

---

## Architecture

### 核心方案：中心编排器模式

引入 `GroupChatOrchestrator` 作为群聊的中心调度器。所有消息（用户消息和 Agent 回复）都经过编排器，由它根据策略分发和调度。

```
用户消息 → Orchestrator → [策略过滤] → Agent A (并行)
                                      → Agent B (串行等A)
                       ← Agent A 回复 ←
                       → [检测@mention] → Agent C
                       ← Agent B 回复 ←
                       ← Agent C 回复 ←
         ← 汇总返回前端（SSE 流式）
```

**选择理由：**

- 渐进复杂度 — 编排器本质是一个调度循环，MVP 可以很简单，后续迭代加功能
- 不侵入现有架构 — 编排器通过调用 `AgentRuntime.astream()` 与现有单 Agent 逻辑交互
- 完美匹配需求 — 串行/并行/依赖调度、@mention 检测、循环防护都是自然的控制流
- API 友好 — 纯 API 动态创建群聊天然对应创建一个编排器实例

**否决方案：**

| 方案 | 否决理由 |
|------|---------|
| 消息总线 + 发布/订阅 | 串行顺序和依赖关系难以实现，架构复杂度对当前规模过度 |
| LangGraph 原生多 Agent 图 | 动态创建群聊需要动态构建图，@mention 动态路由实现别扭 |

---

## Data Models

### ReceiveStrategy — 消息接收策略

```python
class ReceiveStrategy(str, Enum):
    ALL = "all"                    # 接收所有消息
    MENTION_ONLY = "mention_only"  # 只接收 @mention 自己的消息
    KEYWORD = "keyword"            # 消息中包含指定关键词时接收
    NONE = "none"                  # 不主动接收，仅被编排器显式调度时触发
```

### VisibilityStrategy — 历史可见性策略

```python
class VisibilityStrategy(str, Enum):
    FULL = "full"                  # 能看到群聊中所有历史消息
    RECEIVED_ONLY = "received_only" # 只能看到自己接收的消息
    # SUMMARY = "summary"          # Phase 2：看到其他消息的摘要（节省 token）
    #                              # MVP 阶段若配置 summary，回退为 received_only
```

### GroupMember — Agent 群聊成员配置

```python
class GroupMember(BaseModel):
    agent_id: str                              # 引用已注册的 Agent
    receive_strategy: ReceiveStrategy = ReceiveStrategy.ALL
    visibility: VisibilityStrategy = VisibilityStrategy.FULL
    keywords: list[str] = []                   # keyword 策略时使用
    priority: int = 0                          # 串行调度时的优先级（越小越先）
    depends_on: list[str] = []                 # 依赖的其他 agent_id
```

### GroupMessage — 群聊消息

```python
class GroupMessage(BaseModel):
    id: str                                    # UUID
    group_id: str                              # 所属群聊
    sender_type: Literal["user", "agent"]
    sender_id: str                             # user_id 或 agent_id
    content: str                               # 消息正文
    mentions: list[str] = []                   # @mention 的 agent_id 列表
    timestamp: datetime
    metadata: dict = {}                        # 扩展字段
```

### GroupChat — 群聊 Session

```python
class GroupChat(BaseModel):
    group_id: str                              # UUID
    name: str                                  # 群聊名称
    members: list[GroupMember]                 # 参与的 Agent 列表
    dispatch_mode: Literal["parallel", "serial", "dependency"] = "parallel"
    max_rounds: int = 10                       # 最大对话轮次
    max_agent_depth: int = 5                   # 单条消息触发的最大 Agent 链深度
    current_round: int = 0                     # 当前轮次计数
    created_at: datetime
    updated_at: datetime | None = None         # 最后更新时间
```

### 配置层级

消息接收策略采用**两层配置**（不修改 `AgentDefinition`，保持零侵入）：

1. **Session 级配置** — 创建群聊或添加成员时，通过 API 指定策略（默认值由 `GroupMember` 模型提供）
2. **运行时动态调整** — 通过 `PUT /groups/{group_id}/members/{agent_id}` 动态修改

---

## Orchestrator Core Logic

### 主流程

```
GroupChatOrchestrator.handle_message(message)
    │
    ├─ 1. 解析 @mentions（正则提取 @agent_id）
    ├─ 2. 创建 GroupMessage 追加到历史
    ├─ 3. 确定响应 Agent 列表
    │     ├─ receive_strategy == ALL → 加入
    │     ├─ receive_strategy == MENTION_ONLY → 在 mentions 中 → 加入
    │     ├─ receive_strategy == KEYWORD → content 包含 keywords → 加入
    │     └─ receive_strategy == NONE → 跳过
    │
    ├─ 4. 按 dispatch_mode 执行调度
    │     ├─ parallel:    asyncio.gather(*tasks, return_exceptions=True) 并发调用所有目标 Agent
    │     ├─ serial:      按 priority 排序，依次调用
    │     └─ dependency:  拓扑排序 depends_on，按依赖顺序调用
    │                     （若某 Agent 被 receive_strategy 过滤，视为依赖已满足，跳过并记录 warning）
    │
    ├─ 5. 每个 Agent 调用流程：
    │     ├─ 根据 visibility 构建该 Agent 可见的消息上下文
    │     ├─ 调用 AgentRuntime.astream(messages, session_id) 流式获取中间步骤
    │     ├─ 将 Agent 回复封装为 GroupMessage 追加到历史（持久化到 group_messages 表）
    │     └─ 检测回复中的 @mentions → 触发二次分发
    │
    ├─ 6. 循环防护检查
    │     ├─ 当前轮次 >= max_rounds → 终止
    │     └─ 当前 Agent 链深度 >= max_agent_depth → 终止
    │
    └─ 7. 返回本轮所有 Agent 回复列表
```

### @mention 解析规则

解析使用正则 `@([a-zA-Z0-9_-]+)`，匹配消息正文中的 @mention 标记。

| 语法 | 含义 |
|------|------|
| `@agent_id` | 精确匹配特定 Agent（agent_id 须由字母、数字、下划线、连字符组成） |
| `@all` | 所有 Agent（覆盖各自的 receive_strategy） |
| 无 @mention | 走各 Agent 自己的 receive_strategy |

### 循环防护

双重机制：

- **max_rounds** — 群聊总轮次上限。一轮 = 一条用户消息 + 所有 Agent 回复（含链式触发）
- **max_agent_depth** — 单条消息引发的 Agent 链式触发深度上限（A@B → B@C → C@D...）

### 消息上下文构建

根据 `VisibilityStrategy` 为每个 Agent 构建不同的消息视图：

| 策略 | Agent 看到的内容 |
|------|-----------------|
| `full` | 群聊中全部 GroupMessage 转为 LangChain BaseMessage 列表 |
| `received_only` | 仅该 Agent 接收到的消息 + 自己的回复 |
| `summary` | **Phase 2**（MVP 阶段回退为 `received_only`） |

对于 `received_only`，编排器在查询时对历史消息重新执行 `should_receive()` 过滤，确保动态修改策略后立即生效。

### Agent 调用方式

编排器不重新实现 Agent 逻辑，而是直接调用现有的 `AgentRuntime.astream()`：

1. 构建每个 Agent 看到的消息列表（根据 visibility，从 `group_messages` 表查询）
2. 在 system_prompt 中注入群聊上下文（如"你在一个群聊中，其他成员有：XXX"）
3. 使用 `{group_id}:{agent_id}:{round}` 作为 thread_id 进行 checkpoint 隔离（见 Session 策略）
4. 收集回复并管理消息流

### Session 策略（Checkpoint 隔离）

**thread_id 格式：`{group_id}:{agent_id}:{round}`**

每轮调用使用独立 thread_id，确保 LangGraph checkpoint 不会累积历史消息导致 visibility 失效：

- LangGraph 的 `add_messages` reducer 会在 checkpoint 中累积所有消息
- 如果复用同一 thread_id（如 `{group_id}:{agent_id}`），第二轮调用时 checkpoint 中已含第一轮全部消息，visibility 过滤形同虚设
- 使用 `:{round}` 后缀 → 每轮启动全新 checkpoint session，编排器从 `group_messages` 表按 visibility 策略构建完整上下文传入
- Checkpoint 仅用于该轮内 ReAct 多步 tool call 的中间状态持久化

### 流式策略（SSE Streaming）

**使用 `AgentRuntime.astream()` 而非 `arun()` 进行 Agent 调用。**

`astream()` 是异步生成器，逐步 yield `StepLog` 对象，包含：
- `tool_name`: 当前调用的工具名（若为 None 表示最终回复）
- `tool_input`: 工具输入参数
- `observation`: 工具输出结果（字段名为 `observation`）
- `reasoning`: LLM 的推理内容

**最终回复提取规则：** 最后一个 `tool_name is None` 的 StepLog 的 `reasoning` 字段即为 Agent 的最终回答。

**SSE 事件映射：**

| StepLog 状态 | SSE 事件 |
|-------------|---------|
| 第一个 StepLog yield | `agent_start` |
| `tool_name is not None` | `agent_step`（含 tool_name, tool_input） |
| `tool_name is None`（最后一个） | `agent_done`（含 answer） |
| 所有 Agent 完成 | `round_done` |

**串行/依赖模式下的流式处理：** 对于需要等待前序 Agent 完成的模式，编排器先消费完前序 Agent 的全部 StepLog 流（收集最终回复），再启动下一个 Agent 的 astream()。SSE 事件仍实时转发给前端。

### Runtime 生命周期

编排器维护一个 `dict[tuple[str, str], AgentRuntime]` 缓存，key 为 `(group_id, agent_id)`：

- **创建时机：** 首次调用该 Agent 时，通过 `AgentRegistry.get(agent_id)` + `AgentFactory.build_from_definition(definition, checkpointer=...)` 创建并缓存
- **失效时机：** 成员被移除（`DELETE /groups/{group_id}/members/{agent_id}`）时清除缓存
- **群聊删除：** 清除该 group_id 下所有缓存的 runtime

### 并发控制

v1 采用 per-group `asyncio.Lock`，确保同一群聊不会同时处理多条用户消息：

```python
class GroupChatOrchestrator:
    def __init__(self):
        self._locks: dict[str, asyncio.Lock] = {}  # group_id -> Lock

    async def handle_message(self, group_id: str, message: str, user_id: str):
        lock = self._locks.setdefault(group_id, asyncio.Lock())
        async with lock:
            # ... 消息处理逻辑
```

同一群聊的并发消息将排队等待，不同群聊之间完全并行。

---

## REST API Design

### Endpoints

```
POST   /groups                                  创建群聊
GET    /groups                                  列出所有群聊
GET    /groups/{group_id}                       获取群聊详情
DELETE /groups/{group_id}                       删除群聊

POST   /groups/{group_id}/members               添加成员
PUT    /groups/{group_id}/members/{agent_id}    更新成员策略
DELETE /groups/{group_id}/members/{agent_id}    移除成员

POST   /groups/{group_id}/chat                  发送消息（SSE 流式）
GET    /groups/{group_id}/messages              获取消息历史
```

### 创建群聊

```json
POST /groups
{
  "name": "研究分析团队",
  "members": [
    {
      "agent_id": "researcher",
      "receive_strategy": "all",
      "visibility": "full",
      "priority": 0
    },
    {
      "agent_id": "analyst",
      "receive_strategy": "mention_only",
      "visibility": "full",
      "priority": 1,
      "depends_on": ["researcher"]
    }
  ],
  "dispatch_mode": "dependency",
  "max_rounds": 10,
  "max_agent_depth": 5
}

→ 201 Created
{
  "group_id": "uuid-xxx",
  "name": "研究分析团队",
  "members": [...],
  "created_at": "2026-04-10T..."
}
```

### 群聊发消息（SSE 流式）

```
POST /groups/{group_id}/chat
{ "message": "帮我分析一下Q1销售数据 @researcher", "user_id": "user-123" }

→ text/event-stream

event: agent_start
data: {"agent_id": "researcher", "round": 1}

event: agent_step
data: {"agent_id": "researcher", "round": 1, "tool_name": "search", "tool_input": {...}}

event: agent_done
data: {"agent_id": "researcher", "round": 1, "answer": "调研结果如下...@analyst 请接手分析"}

event: agent_start
data: {"agent_id": "analyst", "round": 1, "triggered_by": "researcher"}

event: agent_step
data: {"agent_id": "analyst", "round": 1, "tool_name": "analyze", "tool_input": {...}}

event: agent_done
data: {"agent_id": "analyst", "round": 1, "answer": "分析结论是..."}

event: round_done
data: {"round": 1, "total_agents_responded": 2, "group_id": "uuid-xxx"}
```

### 动态调整成员策略

```json
PUT /groups/{group_id}/members/analyst
{
  "receive_strategy": "all",
  "visibility": "summary",
  "priority": 0
}
→ 200 OK
```

---

## Persistence

### SQLite 表结构

```sql
-- 群聊定义
CREATE TABLE group_chats (
    group_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    dispatch_mode TEXT DEFAULT 'parallel',
    max_rounds INTEGER DEFAULT 10,
    max_agent_depth INTEGER DEFAULT 5,
    current_round INTEGER DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT
);

-- 群聊成员
CREATE TABLE group_members (
    group_id TEXT REFERENCES group_chats(group_id) ON DELETE CASCADE,
    agent_id TEXT NOT NULL,
    receive_strategy TEXT DEFAULT 'all',
    visibility TEXT DEFAULT 'full',
    keywords TEXT DEFAULT '[]',          -- JSON array
    priority INTEGER DEFAULT 0,
    depends_on TEXT DEFAULT '[]',        -- JSON array of agent_ids
    PRIMARY KEY (group_id, agent_id)
);

-- 群聊消息（唯一消息源，编排器和 API 均从此表读取历史）
CREATE TABLE group_messages (
    id TEXT PRIMARY KEY,
    group_id TEXT REFERENCES group_chats(group_id) ON DELETE CASCADE,
    sender_type TEXT NOT NULL,           -- 'user' or 'agent'
    sender_id TEXT NOT NULL,
    content TEXT NOT NULL,
    mentions TEXT DEFAULT '[]',          -- JSON array
    metadata TEXT DEFAULT '{}',          -- JSON object
    timestamp TEXT NOT NULL
);

CREATE INDEX idx_group_messages_group_id ON group_messages(group_id);
CREATE INDEX idx_group_messages_timestamp ON group_messages(group_id, timestamp);
```

### 消息持久化

`group_messages` 表是群聊消息的**唯一数据源**（single source of truth）：
- 编排器在构建 Agent 上下文时从此表查询（按 visibility 策略过滤）
- `GET /groups/{group_id}/messages` API 从此表分页读取
- `GroupChat` 模型不再持有 `messages` 列表，避免内存膨胀

### Agent 会话隔离

每个 Agent 在群聊中的每次调用使用独立的 `thread_id`（格式：`{group_id}:{agent_id}:{round}`）进行 LangGraph checkpoint 隔离，复用现有 `AsyncSqliteSaver`。每轮使用新的 round 编号，确保 checkpoint 不累积历史消息。

---

## Module Structure

```
eeagentforge/
├── groupchat/                        # 新增：群聊模块
│   ├── __init__.py
│   ├── models.py                     # GroupChat, GroupMember, GroupMessage, 策略枚举
│   ├── orchestrator.py               # GroupChatOrchestrator 核心调度逻辑
│   ├── strategy.py                   # 策略过滤器（should_receive, build_context）
│   ├── mention.py                    # @mention 解析工具
│   └── store.py                      # 群聊数据的 CRUD（SQLite）
├── api/
│   └── routers/
│       └── groups.py                 # 新增：群聊 REST 路由
```

### 设计原则

- `groupchat/` 作为独立模块，不修改 `runtime/`、`factory/` 等现有核心模块
- 编排器通过 `AgentFactory.build()` 获取 `AgentRuntime`，调用其 `arun()/astream()` 接口
- 群聊状态管理与单 Agent session 管理完全独立

---

## Error Handling

| 场景 | 处理方式 |
|------|---------|
| Agent 调用超时 | 返回 timeout 消息，标记该 Agent 本轮跳过，不阻塞其他 Agent |
| Agent 调用异常 | 捕获异常，返回 error GroupMessage，继续调度其他 Agent（parallel 模式通过 `return_exceptions=True` 实现） |
| 循环检测触发 | 终止当前消息链，返回 round_done 事件并附带警告信息 |
| 成员 agent_id 不存在 | 创建群聊 / 添加成员时校验，返回 404 |
| 依赖死锁 | 创建时拓扑排序校验 depends_on，有环则拒绝创建并返回 400 |
| 依赖 Agent 被策略过滤 | 视为依赖已满足（skip-wait），记录 warning 日志，继续调度后续 Agent |
| 同一群聊并发消息 | 通过 per-group asyncio.Lock 排队处理，后到的消息等待前一条处理完毕 |

---

## Testing Strategy

### Unit Tests

- `test_models.py` — 数据模型验证（枚举值、默认值、Pydantic 校验）
- `test_strategy.py` — 策略过滤逻辑（should_receive 各种 case）
- `test_mention.py` — @mention 解析（@agent_id、@all、无 mention）
- `test_orchestrator.py` — 编排器调度逻辑（并行/串行/依赖模式、循环防护）
- `test_store.py` — 群聊 CRUD 操作

### Integration Tests

- `test_api_groups.py` — REST API 端到端测试（创建群聊、发消息、成员管理）
- `test_orchestrator_with_agents.py` — 编排器 + stub Agent 集成测试

### Key Test Scenarios

1. 并行模式下多 Agent 同时回复
2. 串行模式下按 priority 顺序回复
3. 依赖模式下拓扑排序正确执行
4. @mention 正确触发目标 Agent
5. Agent 回复中 @mention 触发二次分发
6. max_rounds 和 max_agent_depth 正确终止循环
7. Agent 超时/异常不阻塞其他 Agent（return_exceptions=True）
8. depends_on 有环时拒绝创建
9. 动态添加/移除成员后策略生效
10. visibility 策略正确过滤消息上下文
11. 依赖 Agent 被 receive_strategy 过滤时视为依赖已满足
12. 同一群聊并发消息正确排队（asyncio.Lock）
13. thread_id 格式 `{group_id}:{agent_id}:{round}` 隔离正确
14. astream() 中间步骤正确映射为 SSE 事件
15. summary visibility 回退为 received_only（MVP 阶段）
