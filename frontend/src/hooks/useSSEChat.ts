// src/hooks/useSSEChat.ts
import { useState, useCallback } from "react";

export interface StepLog {
  step: number;
  reasoning: string;
  tool_name: string | null;
  tool_input: Record<string, unknown> | null;
  observation: string | null;
  duration_ms: number;
  timestamp: string;
}

export interface DoneEvent {
  answer: string;
  session_id: string;
  total_steps: number;
}

export type ChatEntry =
  | { type: "user"; message: string; timestamp: string }
  | { type: "step"; stepLog: StepLog };

export interface UseSSEChatReturn {
  entries: ChatEntry[];
  isStreaming: boolean;
  sessionId: string | null;
  error: string | null;
  sendMessage: (agentId: string, message: string) => Promise<void>;
  resumeSession: (agentId: string, targetSessionId: string) => Promise<void>;
  clearSession: () => void;
}

export function useSSEChat(): UseSSEChatReturn {
  const [entries, setEntries] = useState<ChatEntry[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const clearSession = useCallback(() => {
    setSessionId(null);
    setEntries([]);
    setError(null);
  }, []);

  const resumeSession = useCallback(async (agentId: string, targetSessionId: string) => {
    setError(null);
    try {
      const resp = await fetch(`/agents/${agentId}/sessions/${targetSessionId}?format=steps`);
      if (!resp.ok) {
        setError("Failed to load session history.");
        return;
      }
      const data: Array<Record<string, unknown>> = await resp.json();
      const restored: ChatEntry[] = data
        .filter((item) => item.type === "user" || item.type === "step")
        .map((item) => {
          if (item.type === "user") {
            return { type: "user" as const, message: item.content as string, timestamp: "" };
          }
          return {
            type: "step" as const,
            stepLog: {
              step: (item.step as number) || 0,
              reasoning: (item.reasoning as string) || "",
              tool_name: (item.tool_name as string | null) ?? null,
              tool_input: (item.tool_input as Record<string, unknown> | null) ?? null,
              observation: (item.observation as string | null) ?? null,
              duration_ms: (item.duration_ms as number) || 0,
              timestamp: (item.timestamp as string) || "",
            },
          };
        });
      setEntries(restored);
      setSessionId(targetSessionId);
    } catch {
      setError("Failed to load session history.");
    }
  }, []);

  const sendMessage = useCallback(async (agentId: string, message: string) => {
    // Add user message to the timeline immediately
    setEntries((prev) => [
      ...prev,
      { type: "user", message, timestamp: new Date().toISOString() },
    ]);
    setIsStreaming(true);
    setError(null);

    try {
      const response = await fetch(`/agents/${agentId}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message,
          session_id: sessionId,
        }),
      });

      if (!response.ok || !response.body) {
        setError(
          "Failed to send message. Check that the agent's LLM provider is configured correctly."
        );
        return;
      }

      const reader = (response.body as ReadableStream<Uint8Array>).getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() ?? "";

        for (const line of lines) {
          if (line.startsWith("data: ")) {
            try {
              const data = JSON.parse(line.slice(6));
              if ("step" in data && typeof data.step === "number") {
                const step = data as StepLog;
                setEntries((prev) => [...prev, { type: "step", stepLog: step }]);
              }
              if ("session_id" in data && "answer" in data && !("error" in data)) {
                const doneData = data as DoneEvent;
                setSessionId(doneData.session_id);
              }
              if ("error" in data) {
                setError(
                  (data.error as { message?: string })?.message ?? "Stream error"
                );
              }
            } catch {
              // Malformed JSON — skip
            }
          }
        }
      }
    } catch {
      setError(
        "Failed to send message. Check that the agent's LLM provider is configured correctly."
      );
    } finally {
      setIsStreaming(false);
    }
  }, [sessionId]);

  return { entries, isStreaming, sessionId, error, sendMessage, resumeSession, clearSession };
}
