// src/components/HistoryTab.tsx
import { useEffect, useState, useRef, useCallback } from "react";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Separator } from "@/components/ui/separator";
import { Button } from "@/components/ui/button";
import { MessageSquare, User, Bot, Play, Trash2, Check } from "lucide-react";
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
  onResumeSession?: (sessionId: string) => void;
}

export default function HistoryTab({ agent, onResumeSession }: HistoryTabProps) {
  const [sessions, setSessions] = useState<SessionSummary[]>([]);
  const [selectedSession, setSelectedSession] = useState<string | null>(null);
  const [messages, setMessages] = useState<SessionMessage[]>([]);
  const [loadingMessages, setLoadingMessages] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [confirmId, setConfirmId] = useState<string | null>(null);
  const confirmTimer = useRef<ReturnType<typeof setTimeout>>();

  const handleDelete = useCallback(async (sessionId: string) => {
    if (confirmId !== sessionId) {
      // First click: enter confirm state
      setConfirmId(sessionId);
      clearTimeout(confirmTimer.current);
      confirmTimer.current = setTimeout(() => setConfirmId(null), 2000);
      return;
    }
    // Second click: perform delete
    clearTimeout(confirmTimer.current);
    setConfirmId(null);
    setDeletingId(sessionId);
    try {
      const res = await fetch(`/agents/${agent.agent_id}/sessions/${sessionId}`, {
        method: "DELETE",
      });
      if (res.ok) {
        setSessions((prev) => prev.filter((s) => s.session_id !== sessionId));
        if (selectedSession === sessionId) {
          setSelectedSession(null);
          setMessages([]);
        }
      } else {
        setError("Failed to delete session.");
      }
    } catch {
      setError("Failed to delete session.");
    } finally {
      setDeletingId(null);
    }
  }, [agent.agent_id, confirmId, selectedSession]);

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
    <div className="flex h-full min-h-0 gap-0">
      {/* Session list — 240px */}
      <div className="w-60 shrink-0 border-r border-border flex flex-col min-h-0">
        <p className="text-xs font-semibold text-muted-foreground px-3 py-2 uppercase tracking-wider shrink-0">
          Conversations
        </p>
        <Separator />
        <ScrollArea className="flex-1 min-h-0">
          {sessions.length === 0 ? (
            <div className="flex flex-col items-center py-8 px-3 text-center">
              <MessageSquare className="h-5 w-5 text-muted-foreground/50 mb-2" />
              <p className="text-xs text-muted-foreground">
                No conversations yet. Start a chat to see history here.
              </p>
            </div>
          ) : (
            <div className="divide-y divide-border">
              {sessions.map((s) => (
                <div
                  key={s.session_id}
                  className={cn(
                    "group relative w-full text-left px-3 py-3 hover:bg-accent/30 transition-colors cursor-pointer",
                    selectedSession === s.session_id && "bg-primary/10"
                  )}
                  onClick={() => setSelectedSession(s.session_id)}
                >
                  <p className="text-xs text-muted-foreground">
                    {formatDate(s.created_at)}
                  </p>
                  <p className="text-sm truncate mt-0.5 pr-6">
                    {s.last_message_preview || "No preview"}
                  </p>
                  <button
                    className={cn(
                      "absolute right-2 top-1/2 -translate-y-1/2 transition-all p-1 rounded",
                      confirmId === s.session_id
                        ? "opacity-100 bg-destructive/15 text-destructive"
                        : "opacity-0 group-hover:opacity-100 text-muted-foreground hover:bg-destructive/10 hover:text-destructive"
                    )}
                    onClick={(e) => {
                      e.stopPropagation();
                      handleDelete(s.session_id);
                    }}
                    disabled={deletingId === s.session_id}
                    title={confirmId === s.session_id ? "再次点击确认删除" : "删除会话"}
                  >
                    {confirmId === s.session_id
                      ? <Check className="h-3.5 w-3.5" />
                      : <Trash2 className="h-3.5 w-3.5" />}
                  </button>
                </div>
              ))}
            </div>
          )}
        </ScrollArea>
      </div>

      {/* Message view — flex-1 */}
      <div className="flex-1 min-w-0 min-h-0 flex flex-col">
        {/* Resume button bar */}
        {selectedSession && onResumeSession && (
          <div className="shrink-0 flex items-center justify-between px-4 py-2 border-b border-border">
            <span className="text-xs text-muted-foreground truncate">
              Session: {selectedSession.slice(0, 8)}...
            </span>
            <Button
              size="sm"
              className="gap-1.5 h-7 text-xs"
              onClick={() => onResumeSession(selectedSession)}
            >
              <Play className="h-3 w-3" />
              Resume Conversation
            </Button>
          </div>
        )}
        <ScrollArea className="flex-1 min-h-0 px-4 py-3">
          {error && <p className="text-destructive text-sm">{error}</p>}
          {!selectedSession && (
            <div className="flex flex-col items-center justify-center py-16 text-center">
              <MessageSquare className="h-6 w-6 text-muted-foreground/40 mb-2" />
              <p className="text-sm text-muted-foreground">
                Select a conversation to view messages.
              </p>
            </div>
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
                  "flex gap-2",
                  msg.role === "user" ? "justify-end" : "justify-start"
                )}
              >
                {msg.role === "assistant" && (
                  <div className="shrink-0 w-6 h-6 rounded-full bg-secondary flex items-center justify-center mt-0.5">
                    <Bot className="h-3 w-3 text-secondary-foreground" />
                  </div>
                )}
                <div
                  className={cn(
                    "max-w-[80%] rounded-lg px-3 py-2 text-sm",
                    msg.role === "user"
                      ? "bg-primary text-primary-foreground rounded-tr-sm"
                      : "bg-card border border-border"
                  )}
                >
                  <p className="whitespace-pre-wrap">{msg.content}</p>
                </div>
                {msg.role === "user" && (
                  <div className="shrink-0 w-6 h-6 rounded-full bg-primary/10 flex items-center justify-center mt-0.5">
                    <User className="h-3 w-3 text-primary" />
                  </div>
                )}
              </div>
            ))}
          </div>
        </ScrollArea>
      </div>
    </div>
  );
}
