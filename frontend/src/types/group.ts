// src/types/group.ts — TypeScript types for multi-agent group chat

import type { AgentSummary } from "@/App";

// --- Backend model mirrors ---

export interface GroupMember {
  agent_id: string;
  receive_strategy: string;
  visibility: string;
  keywords: string[];
  priority: number;
  depends_on: string[];
}

/** Returned by GET /groups/ and GET /groups/{id} */
export interface GroupSummary {
  group_id: string;
  name: string;
  dispatch_mode: "parallel" | "serial" | "dependency";
  max_rounds: number;
  max_agent_depth: number;
  current_round: number;
  members: GroupMember[];
  created_at: string;
  updated_at: string | null;
}

/** Full group detail — same shape as summary since API returns full object */
export type GroupDetail = GroupSummary;

/** Returned by GET /groups/{id}/messages */
export interface GroupMessage {
  id: string;
  group_id: string;
  sender_type: "user" | "agent";
  sender_id: string;
  content: string;
  mentions: string[];
  metadata: Record<string, unknown>;
  timestamp: string;
}

// --- SSE event types (from backend orchestrator) ---

export type GroupSSEEvent =
  | { event: "agent_start"; agent_id: string; round: number }
  | { event: "agent_step"; agent_id: string; round: number; tool_name: string; tool_input: Record<string, unknown> | null }
  | { event: "agent_done"; agent_id: string; round: number; answer: string }
  | { event: "agent_error"; agent_id: string; error: string }
  | { event: "round_done"; round: number }
  | { event: "error"; message: string };

// --- UI-side rendering types ---

export type GroupChatEntry =
  | { type: "user"; message: string; timestamp: string }
  | { type: "agent_start"; agentId: string; round: number }
  | { type: "agent_step"; agentId: string; round: number; toolName: string; toolInput: Record<string, unknown> | null }
  | { type: "agent_done"; agentId: string; round: number; answer: string }
  | { type: "agent_error"; agentId: string; error: string }
  | { type: "round_done"; round: number };

// --- Active agent thinking state ---

export interface ActiveAgentInfo {
  currentTool: string | null;
  stepCount: number;
}

// --- App-level selection state ---

export type Selection =
  | { kind: "agent"; agent: AgentSummary }
  | { kind: "group"; group: GroupSummary };
