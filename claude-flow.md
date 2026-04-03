# claude-flow 沙盒测试环境

> 本目录是 使用 [hgahlot/claude-flow](https://github.com/hgahlot/claude-flow) 流水线一次性生成的测试项目，claude环境隔离，与全局 OMC + superpowers 配置完全隔离。


---

## 决策背景

### 为什么要隔离

当前全局环境已安装：
- **oh-my-claudecode (OMC)** — 多 Agent 编排层，通过 hooks 全程拦截
- **superpowers** — 强制 skill 调用工作流

`hgahlot/claude-flow` 与两者存在以下冲突风险：

| 冲突点 | 风险 |
|--------|------|
| superpowers 重复安装（不同路径） | 高 |
| SessionStart 三套上下文叠加，语义混乱 | 高 |
| 行为指令互相声称"最高优先级" | 高 |

**结论：不在全局安装，使用独立目录 + 沙盒 HOME 双重隔离。**

---

## 安装方案

### 使用的双重隔离策略

```
独立目录隔离：本地文件只写入 /Users/admin/workspace/xingzhu-demo/claude-flow/.claude/
沙盒 HOME 隔离：HOME=~/sandbox/cf-home，全局写入不污染真实 ~/.claude/
--skip-global：跳过 gstack/superpowers/Claude-Mem/ralph 的全局安装
```

### 安装命令（已执行，无需重复）

```bash
git clone https://github.com/hgahlot/claude-flow.git /tmp/claude-flow
mkdir -p ~/sandbox/cf-home/.claude
HOME=~/sandbox/cf-home bash /tmp/claude-flow/setup.sh --skip-global
```

---

## 已安装的内容

### 本地（此目录 .claude/ 下）

| 路径 | 内容 |
|------|------|
| `.claude/commands/gsd/` | GSD 50 个斜杠命令 |
| `.claude/agents/` | GSD 17 个 Agent |
| `.claude/commands/flow.md` | `/flow` 路由命令 |
| `.claude/commands/plan.md` | `/plan` |
| `.claude/commands/tdd.md` | `/tdd` |
| `.claude/commands/checkpoint.md` | `/checkpoint` |
| `.claude/commands/build-fix.md` | `/build-fix` |
| `.claude/commands/discover.md` | `/discover` |
| `.claude/commands/integrate.md` | `/integrate` |
| `.claude/hooks/session-health-check.js` | 每次会话启动健康检查 |
| `.claude/skills/` | UI/UX Pro Max 设计技能 |
| `.claude/settings.json` | 已注入 SessionStart hook |
| `CLAUDE.md` / `STATE.md` 等 | 项目模板文件 |

### 沙盒 HOME（~/sandbox/cf-home/ 下）

| 路径 | 内容 |
|------|------|
| `~/sandbox/cf-home/.claude-flow/discover.js` | GitHub Trending 扫描脚本 |
| `~/sandbox/cf-home/.claude-flow/integrate.js` | 工具集成脚本 |
| `~/sandbox/cf-home/.bun/` | Bun 运行时 |

### 未安装（--skip-global 跳过）

- gstack（Garry Tan 技能）
- Superpowers（已有全局安装）
- Claude-Mem（SQLite 记忆系统）
- ralph-wiggum（自主迭代 Agent）

---

## 已知问题

### 1. crontab 写入失败（无害）

**现象：** 安装脚本 Phase 7 退出码 1
**原因：** 脚本尝试写入 `0 9 * * 1 node ~/.claude-flow/discover.js` 到 crontab，因空 crontab 返回非零码导致脚本中断
**影响：** crontab 实际为空，无污染；每周自动发现功能不可用，但不影响任何核心命令
**手动触发：** `node ~/sandbox/cf-home/.claude-flow/discover.js`

---

## 使用方式

### 启动

```bash
cd /Users/admin/workspace/xingzhu-demo/claude-flow
HOME=~/sandbox/cf-home claude
```

### 核心命令

| 命令 | 作用 |
|------|------|
| `/flow` | 读取 STATE.md，判断当前开发阶段，推荐下一步 |
| `/gsd:new-project` | 新项目引导（discuss → spec → plan → build） |
| `/plan` | 生成项目计划 |
| `/tdd` | TDD 模式开发 |
| `/checkpoint` | 保存当前进度快照 |
| `/build-fix` | 自动修复构建错误 |
| `/discover` | 手动触发 GitHub Trending 扫描 |
| `/integrate` | 接入外部工具/文档到 flow 体系 |

### 开发流水线

```
THINK → DESIGN → INIT → [ PLAN → BUILD → TEST → REVIEW → ACCEPT ] → SHIP → DEPLOY → MONITOR
                          └────── 每个 feature 循环 ──────────────┘
```

STATE.md 记录当前所处阶段，`/flow` 基于此给出下一步建议。

---

## 清理方式

```bash
# 删除本测试目录
rm -rf /Users/admin/workspace/xingzhu-demo/claude-flow

# 删除沙盒 HOME
rm -rf ~/sandbox/cf-home

# 删除克隆的安装源
rm -rf /tmp/claude-flow
```

真实 `~/.claude/` 和全局 OMC + superpowers 配置**不受任何影响**。
