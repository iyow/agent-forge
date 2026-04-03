// src/components/MemoryTab.tsx
import { useEffect, useState } from "react";
import { Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import type { AgentSummary } from "@/App";

interface MemoryItem {
  id?: string;
  memory_id?: string;
  memory?: string;
  text?: string;
  content?: string;
  created_at?: string;
  [key: string]: unknown;
}

interface MemoryTabProps {
  agent: AgentSummary;
}

function getMemoryId(item: MemoryItem): string | undefined {
  return item.id ?? item.memory_id;
}

function getMemoryText(item: MemoryItem): string {
  return (item.memory ?? item.text ?? item.content ?? JSON.stringify(item)) as string;
}

function formatDate(iso: string | undefined): string {
  if (!iso) return "—";
  try {
    return new Date(iso).toLocaleDateString();
  } catch {
    return iso;
  }
}

export default function MemoryTab({ agent }: MemoryTabProps) {
  const [memories, setMemories] = useState<MemoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadMemories = () => {
    setLoading(true);
    fetch(`/agents/${agent.agent_id}/memories`)
      .then((r) => r.json())
      .then((data) => setMemories(Array.isArray(data) ? data : []))
      .catch(() => setError("Failed to load memory entries."))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    setMemories([]);
    setError(null);
    if (agent.memory_strategy === "persistent") {
      loadMemories();
    } else {
      setLoading(false);
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [agent.agent_id, agent.memory_strategy]);

  const handleDelete = async (item: MemoryItem) => {
    const memId = getMemoryId(item);
    if (!memId) return;

    // Optimistic removal
    setMemories((prev) => prev.filter((m) => getMemoryId(m) !== memId));

    const resp = await fetch(
      `/agents/${agent.agent_id}/memories/${memId}`,
      { method: "DELETE" }
    );

    if (!resp.ok) {
      // Rollback
      setMemories((prev) => [...prev, item]);
      setError("Failed to delete memory. Please try again.");
    }
  };

  if (agent.memory_strategy !== "persistent") {
    return (
      <div className="flex items-center justify-center h-full">
        <p className="text-sm text-muted-foreground text-center max-w-xs">
          This agent does not use persistent memory.
        </p>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-full">
      {error && (
        <p className="text-destructive text-sm px-1 pb-2 shrink-0">{error}</p>
      )}

      <ScrollArea className="flex-1">
        {loading ? (
          <p className="text-sm text-muted-foreground text-center py-8">
            Loading...
          </p>
        ) : memories.length === 0 ? (
          <p className="text-sm text-muted-foreground text-center py-8">
            No memories yet — run some conversations with persistent memory strategy.
          </p>
        ) : (
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-border">
                <th className="text-xs font-semibold text-muted-foreground text-left px-2 py-2">
                  Memory Text
                </th>
                <th className="text-xs font-semibold text-muted-foreground text-left px-2 py-2 w-[120px]">
                  Date
                </th>
                <th className="w-[44px]" />
              </tr>
            </thead>
            <tbody>
              {memories.map((item, i) => (
                <tr key={i} className="border-b border-border hover:bg-accent/20">
                  <td className="px-2 py-2 align-top">
                    <p className="leading-relaxed">{getMemoryText(item)}</p>
                  </td>
                  <td className="px-2 py-2 text-xs text-muted-foreground align-top">
                    {formatDate(item.created_at as string | undefined)}
                  </td>
                  <td className="px-2 py-2 align-top">
                    <Button
                      variant="ghost"
                      size="icon"
                      aria-label="Delete this memory"
                      onClick={() => handleDelete(item)}
                      className="h-7 w-7 text-muted-foreground hover:text-destructive min-h-[44px] min-w-[44px]"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </ScrollArea>
    </div>
  );
}
