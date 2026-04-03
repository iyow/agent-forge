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

export interface UseSSEChatReturn {
  steps: StepLog[];
  isStreaming: boolean;
  sessionId: string | null;
  error: string | null;
  sendMessage: (agentId: string, message: string) => Promise<void>;
  clearSession: () => void;
}

export function useSSEChat(): UseSSEChatReturn {
  const [steps, setSteps] = useState<StepLog[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const clearSession = useCallback(() => {
    setSessionId(null);
    setSteps([]);
    setError(null);
  }, []);

  const sendMessage = useCallback(async (agentId: string, message: string) => {
    setIsStreaming(true);
    setError(null);

    try {
      const response = await fetch(`/agents/${agentId}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message,
          session_id: sessionId, // null on first call, UUID on subsequent (D-13/D-14)
        }),
      });

      if (!response.ok || !response.body) {
        setError(
          "Failed to send message. Check that the agent's LLM provider is configured correctly."
        );
        return;
      }

      // Use ReadableStream API (fetch + ReadableStream, NOT EventSource — EventSource is GET-only)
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
              // step event
              if ("step" in data && typeof data.step === "number") {
                const step = data as StepLog;
                setSteps((prev) => [...prev, step]);
              }
              // done event — "answer" field is only present in done events, not error events
              if ("session_id" in data && "answer" in data && !("error" in data)) {
                const doneData = data as DoneEvent;
                setSessionId(doneData.session_id);
              }
              // error event — do NOT update sessionId to avoid contaminating next chat turn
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

  return { steps, isStreaming, sessionId, error, sendMessage, clearSession };
}
