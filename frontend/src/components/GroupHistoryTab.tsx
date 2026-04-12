// src/components/GroupHistoryTab.tsx
import { useEffect, useState } from "react";
import { User } from "lucide-react";
import { ScrollArea } from "@/components/ui/scroll-area";
import { AgentAvatar } from "@/components/GroupMemberBadge";
import type { GroupDetail, GroupMessage } from "@/types/group";

interface GroupHistoryTabProps {
  group: GroupDetail;
}

export default function GroupHistoryTab({ group }: GroupHistoryTabProps) {
  const [messages, setMessages] = useState<GroupMessage[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const allAgentIds = group.members.map((m) => m.agent_id);

  useEffect(() => {
    setIsLoading(true);
    setError(null);
    fetch(`/groups/${group.group_id}/messages?limit=200`)
      .then((r) => {
        if (!r.ok) throw new Error("Failed to load");
        return r.json();
      })
      .then((data) => setMessages(Array.isArray(data) ? data : []))
      .catch(() => setError("Failed to load message history."))
      .finally(() => setIsLoading(false));
  }, [group.group_id]);

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-full text-muted-foreground">
        <p className="text-sm">Loading history...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex items-center justify-center h-full">
        <p className="text-sm text-destructive">{error}</p>
      </div>
    );
  }

  if (messages.length === 0) {
    return (
      <div className="flex items-center justify-center h-full text-muted-foreground">
        <p className="text-sm">No messages yet.</p>
      </div>
    );
  }

  return (
    <ScrollArea className="h-full pr-2">
      <div className="space-y-3 pb-2">
        {messages.map((msg) => {
          const time = new Date(msg.timestamp).toLocaleString();
          if (msg.sender_type === "user") {
            return (
              <div key={msg.id} className="flex justify-end gap-2">
                <div className="max-w-[80%]">
                  <div className="rounded-2xl rounded-tr-sm bg-primary text-primary-foreground px-4 py-2.5">
                    <p className="text-sm leading-relaxed whitespace-pre-wrap">{msg.content}</p>
                  </div>
                  <p className="text-xs text-muted-foreground mt-0.5 text-right">{time}</p>
                </div>
                <div className="shrink-0 w-7 h-7 rounded-full bg-primary/10 flex items-center justify-center mt-0.5">
                  <User className="h-3.5 w-3.5 text-primary" />
                </div>
              </div>
            );
          }
          return (
            <div key={msg.id} className="flex gap-2">
              <AgentAvatar agentId={msg.sender_id} allAgentIds={allAgentIds} className="mt-0.5" />
              <div className="max-w-[85%]">
                <span className="text-xs font-medium text-muted-foreground">{msg.sender_id}</span>
                <div className="rounded-lg border border-border bg-card px-3 py-2.5 mt-0.5">
                  <p className="text-sm leading-relaxed whitespace-pre-wrap">{msg.content}</p>
                </div>
                <p className="text-xs text-muted-foreground mt-0.5">{time}</p>
              </div>
            </div>
          );
        })}
      </div>
    </ScrollArea>
  );
}
