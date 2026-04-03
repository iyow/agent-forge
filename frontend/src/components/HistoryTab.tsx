// src/components/HistoryTab.tsx
import { useEffect, useState } from "react";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Separator } from "@/components/ui/separator";
import { cn } from "@/lib/utils";
import type { AgentSummary } from "@/App";

interface SessionSummary {
  session_id: string;
  created_at: string;
  last_message_preview: string;
}

interface SessionMessage {
  role: "user" | "assistant";
  content: string;
}

interface HistoryTabProps {
  agent: AgentSummary;
}

export default function HistoryTab({ agent }: HistoryTabProps) {
  const [sessions, setSessions] = useState<SessionSummary[]>([]);
  const [selectedSession, setSelectedSession] = useState<string | null>(null);
  const [messages, setMessages] = useState<SessionMessage[]>([]);
  const [loadingMessages, setLoadingMessages] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Load sessions on mount and when agent changes
  useEffect(() => {
    setSessions([]);
    setSelectedSession(null);
    setMessages([]);
    setError(null);
    fetch(`/agents/${agent.agent_id}/sessions`)
      .then((r) => r.json())
      .then((data) => setSessions(Array.isArray(data) ? data : []))
      .catch(() => setError("Failed to load conversation history."));
  }, [agent.agent_id]);

  // Load messages when a session is selected
  useEffect(() => {
    if (!selectedSession) return;
    setLoadingMessages(true);
    setMessages([]);
    fetch(`/agents/${agent.agent_id}/sessions/${selectedSession}`)
      .then((r) => r.json())
      .then((data) => setMessages(Array.isArray(data) ? data : []))
      .catch(() => setError("Failed to load conversation history."))
      .finally(() => setLoadingMessages(false));
  }, [agent.agent_id, selectedSession]);

  const formatDate = (iso: string) => {
    try {
      return new Date(iso).toLocaleString(undefined, {
        dateStyle: "short",
        timeStyle: "short",
      });
    } catch {
      return iso;
    }
  };

  return (
    <div className="flex h-full gap-0">
      {/* Session list — 240px */}
      <div className="w-60 shrink-0 border-r border-border flex flex-col">
        <p className="text-xs font-semibold text-muted-foreground px-3 py-2 uppercase tracking-wider shrink-0">
          Conversations
        </p>
        <Separator />
        <ScrollArea className="flex-1">
          {sessions.length === 0 ? (
            <p className="text-xs text-muted-foreground px-3 py-4">
              No conversations yet. Start a chat to see history here.
            </p>
          ) : (
            <div className="divide-y divide-border">
              {sessions.map((s) => (
                <button
                  key={s.session_id}
                  onClick={() => setSelectedSession(s.session_id)}
                  className={cn(
                    "w-full text-left px-3 py-3 hover:bg-accent/30 transition-colors",
                    selectedSession === s.session_id && "bg-primary/10"
                  )}
                >
                  <p className="text-xs text-muted-foreground">
                    {formatDate(s.created_at)}
                  </p>
                  <p className="text-sm truncate mt-0.5">
                    {s.last_message_preview || "No preview"}
                  </p>
                </button>
              ))}
            </div>
          )}
        </ScrollArea>
      </div>

      {/* Message view — flex-1 */}
      <div className="flex-1 min-w-0 flex flex-col">
        <ScrollArea className="flex-1 px-4 py-3">
          {error && <p className="text-destructive text-sm">{error}</p>}
          {!selectedSession && (
            <p className="text-sm text-muted-foreground text-center py-8">
              Select a conversation to view messages.
            </p>
          )}
          {loadingMessages && (
            <p className="text-sm text-muted-foreground text-center py-4">
              Loading...
            </p>
          )}
          <div className="space-y-3">
            {messages.map((msg, i) => (
              <div
                key={i}
                className={cn(
                  "flex",
                  msg.role === "user" ? "justify-end" : "justify-start"
                )}
              >
                <div
                  className={cn(
                    "max-w-[80%] rounded-lg px-3 py-2 text-sm",
                    msg.role === "user"
                      ? "bg-primary text-primary-foreground"
                      : "bg-card border border-border"
                  )}
                >
                  <p className="whitespace-pre-wrap">{msg.content}</p>
                </div>
              </div>
            ))}
          </div>
        </ScrollArea>
      </div>
    </div>
  );
}
