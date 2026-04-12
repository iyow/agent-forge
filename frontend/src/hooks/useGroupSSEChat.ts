// src/hooks/useGroupSSEChat.ts
import { useState, useCallback } from "react";
import type { GroupSSEEvent, GroupChatEntry, GroupMessage, ActiveAgentInfo } from "@/types/group";

export interface UseGroupSSEChatReturn {
  entries: GroupChatEntry[];
  isStreaming: boolean;
  error: string | null;
  activeAgents: Map<string, ActiveAgentInfo>;
  sendMessage: (groupId: string, message: string) => Promise<void>;
  loadHistory: (groupId: string) => Promise<void>;
  clearChat: () => void;
}

function sseEventToEntry(event: GroupSSEEvent): GroupChatEntry | null {
  switch (event.event) {
    case "agent_start":
      return { type: "agent_start", agentId: event.agent_id, round: event.round };
    case "agent_step":
      return {
        type: "agent_step",
        agentId: event.agent_id,
        round: event.round,
        toolName: event.tool_name,
        toolInput: event.tool_input,
      };
    case "agent_done":
      return { type: "agent_done", agentId: event.agent_id, round: event.round, answer: event.answer };
    case "agent_error":
      return { type: "agent_error", agentId: event.agent_id, error: event.error };
    case "round_done":
      return { type: "round_done", round: event.round };
    case "error":
      return null; // Handled separately via setError
  }
}

function messageToEntry(msg: GroupMessage): GroupChatEntry {
  if (msg.sender_type === "user") {
    return { type: "user", message: msg.content, timestamp: msg.timestamp };
  }
  // Agent messages from history render as agent_done (final answer)
  return { type: "agent_done", agentId: msg.sender_id, round: 0, answer: msg.content };
}

export function useGroupSSEChat(): UseGroupSSEChatReturn {
  const [entries, setEntries] = useState<GroupChatEntry[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [activeAgents, setActiveAgents] = useState<Map<string, ActiveAgentInfo>>(new Map());

  const clearChat = useCallback(() => {
    setEntries([]);
    setError(null);
    setActiveAgents(new Map());
  }, []);

  const loadHistory = useCallback(async (groupId: string) => {
    setError(null);
    try {
      const resp = await fetch(`/groups/${groupId}/messages?limit=200`);
      if (!resp.ok) {
        setError("Failed to load message history.");
        return;
      }
      const messages: GroupMessage[] = await resp.json();
      setEntries(messages.map(messageToEntry));
    } catch {
      setError("Failed to load message history.");
    }
  }, []);

  const sendMessage = useCallback(async (groupId: string, message: string) => {
    setEntries((prev) => [
      ...prev,
      { type: "user", message, timestamp: new Date().toISOString() },
    ]);
    setIsStreaming(true);
    setError(null);
    setActiveAgents(new Map());

    try {
      const response = await fetch(`/groups/${groupId}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message }),
      });

      if (!response.ok || !response.body) {
        setError("Failed to send message. Check that all agents in the group are configured correctly.");
        return;
      }

      const reader = (response.body as ReadableStream<Uint8Array>).getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let currentEventType = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() ?? "";

        for (const line of lines) {
          if (line.startsWith("event: ")) {
            currentEventType = line.slice(7).trim();
          } else if (line.startsWith("data: ")) {
            try {
              const data = JSON.parse(line.slice(6));
              const event: GroupSSEEvent = { ...data, event: currentEventType || data.event };

              // Update activeAgents tracking
              if (event.event === "agent_start") {
                setActiveAgents((prev) => {
                  const next = new Map(prev);
                  next.set(event.agent_id, { currentTool: null, stepCount: 0 });
                  return next;
                });
              } else if (event.event === "agent_step") {
                setActiveAgents((prev) => {
                  const next = new Map(prev);
                  const info = next.get(event.agent_id);
                  next.set(event.agent_id, {
                    currentTool: event.tool_name,
                    stepCount: (info?.stepCount ?? 0) + 1,
                  });
                  return next;
                });
              } else if (event.event === "agent_done" || event.event === "agent_error") {
                setActiveAgents((prev) => {
                  const next = new Map(prev);
                  next.delete(event.agent_id);
                  return next;
                });
              }

              // Handle error events specially
              if (event.event === "error") {
                setError(event.message);
              } else {
                const entry = sseEventToEntry(event);
                if (entry) {
                  setEntries((prev) => [...prev, entry]);
                }
              }
            } catch {
              // Malformed JSON — skip
            }
            currentEventType = "";
          } else if (line.trim() === "") {
            // Blank line resets state (SSE spec)
            currentEventType = "";
          }
        }
      }
    } catch {
      setError("Failed to send message. Check that all agents in the group are configured correctly.");
    } finally {
      setIsStreaming(false);
      setActiveAgents(new Map());
    }
  }, []);

  return { entries, isStreaming, error, activeAgents, sendMessage, loadHistory, clearChat };
}
