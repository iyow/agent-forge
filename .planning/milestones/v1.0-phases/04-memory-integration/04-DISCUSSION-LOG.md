# Phase 4: Memory Integration - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-04-02
**Phase:** 04-memory-integration
**Mode:** discuss
**Areas discussed:** Session scope, Token budget mechanism, Memory injection format, RUNTIME-04 scope

---

## Session Scope

| Option | Description | Selected |
|--------|-------------|----------|
| Single arun() = one session | A "session" is exactly one arun() call. MEMORY-01 already satisfied by Phase 3. session_only = no mem0. | ✓ |
| Multiple arun() calls share a session | Requires SQLite checkpointer + session_id in Phase 4. More capable, significantly more complex. | |

**User's choice:** Option A: single arun() = one session
**Notes:** User asked for clarification on the difference. After explanation that Phase 5 is designed for session_id and checkpointer management, user confirmed Option A as the correct choice.

---

## Token Budget Mechanism

| Option | Description | Selected |
|--------|-------------|----------|
| top_k limit in mem0 search | Pass top_k=N to mem0 search. Simple, no extra deps. | ✓ (Claude's discretion) |
| tiktoken token counting | Accurate token count, adds tiktoken dependency. | |
| Fixed character cap | Simple approximation, no extra deps, less accurate. | |

**User's choice:** "你根据系统架构选择合适的" — deferred to Claude's discretion
**Notes:** Claude selected `top_k=5` default. Rationale: mem0 ranks by relevance, top_k is the natural control mechanism. Zero extra dependencies, consistent with project philosophy.

---

## Memory Injection Format

| Option | Description | Selected |
|--------|-------------|----------|
| 独立 SystemMessage 块 | Memories injected as separate SystemMessage after system_prompt. | ✓ |
| 内联追加到 system_prompt | Memories appended inline to existing system_prompt string. | |
| HumanMessage 前缀 | Memories prepended as HumanMessage before user message. | |
| 你来决定 | Claude decides implementation detail. | |

**User's choice:** 独立 SystemMessage 块 (separate SystemMessage block)
**Notes:** Follow-up question: `none` strategy handling → user deferred to Claude's discretion. Claude decided: skip all mem0 calls entirely when strategy is `none` or `session_only`.

---

## RUNTIME-04 Scope

| Option | Description | Selected |
|--------|-------------|----------|
| 现在实现，与记忆集成一起做 | Implement in Phase 4 alongside memory. Post-ReAct extraction step. | ✓ |
| 保留 stub，延到 Phase 5/6 | Keep stub, RUNTIME-04 remains Pending. | |

**User's choice:** 现在实现，与记忆集成一起做 (implement now with memory integration)
**Follow-up — where to apply structured output:**
| Option | Description | Selected |
|--------|-------------|----------|
| ReAct 后格式化提取步骤 | ReAct runs normally, then single post-processing LLM call with_structured_output. | ✓ |
| 内联到最后一个 reason 步骤 | Structured output logic inline in final reason step. | |

**Notes:** Post-ReAct approach keeps tool calling and memory injection unaffected. Clean separation.

---

## Claude's Discretion

- `top_k=5` default for mem0 search (token budget mechanism)
- `none` strategy: skip all mem0 calls entirely, zero injection
- `session_only` strategy: same as `none` for mem0 purposes (no mem0 involvement)
- mem0 `Memory()` instantiation pattern: researcher to verify exact API
- Memory module location: `eeagentforge/memory/` vs inline in runtime — Claude decides

## Deferred Ideas

- `top_k` as YAML-configurable field → Phase 5+
- LangGraph SQLite checkpointer + session_id → Phase 5
- Memory management UI → Phase 7
