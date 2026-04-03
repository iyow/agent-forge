// src/components/Sidebar.tsx
import { useEffect, useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Separator } from "@/components/ui/separator";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { cn } from "@/lib/utils";
import type { AgentSummary } from "@/App";
import CreateAgentDialog from "@/components/CreateAgentDialog";

interface SidebarProps {
  selectedAgentId: string | null;
  onSelect: (agent: AgentSummary) => void;
  onAgentsChanged: () => void;
  refreshKey: number;
}

const MEMORY_BADGE_CLASSES: Record<string, string> = {
  none: "bg-muted text-muted-foreground",
  session_only: "bg-blue-500/20 text-blue-400",
  persistent: "bg-green-500/20 text-green-400",
};

export default function Sidebar({
  selectedAgentId,
  onSelect,
  onAgentsChanged,
  refreshKey,
}: SidebarProps) {
  const [agents, setAgents] = useState<AgentSummary[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [createOpen, setCreateOpen] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<AgentSummary | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  useEffect(() => {
    setIsLoading(true);
    fetch("/agents/")
      .then((r) => r.json())
      .then((data) => {
        setAgents(Array.isArray(data) ? data : []);
      })
      .catch(() => setAgents([]))
      .finally(() => setIsLoading(false));
  }, [refreshKey]);

  const handleDeleteConfirm = async () => {
    if (!deleteTarget) return;
    setDeletingId(deleteTarget.agent_id);
    try {
      await fetch(`/agents/${deleteTarget.agent_id}`, { method: "DELETE" });
      setAgents((prev) => prev.filter((a) => a.agent_id !== deleteTarget.agent_id));
      onAgentsChanged();
    } finally {
      setDeletingId(null);
      setDeleteTarget(null);
    }
  };

  return (
    <aside className="w-64 shrink-0 border-r border-border flex flex-col h-full">
      {/* Sidebar header */}
      <div className="flex items-center justify-between px-4 py-3 shrink-0">
        <span className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
          Agents
        </span>
        <Button
          variant="ghost"
          size="icon"
          aria-label="Create new agent"
          onClick={() => setCreateOpen(true)}
          className="h-7 w-7"
        >
          <Plus className="h-4 w-4" />
        </Button>
      </div>
      <Separator />

      {/* Agent list */}
      <ScrollArea className="flex-1 px-2 py-2">
        {isLoading ? (
          <p className="text-xs text-muted-foreground px-2 py-4">Loading...</p>
        ) : agents.length === 0 ? (
          <p className="text-xs text-muted-foreground px-2 py-4 leading-relaxed">
            No agents registered. Click + to create your first agent.
          </p>
        ) : (
          <div className="space-y-1">
            {agents.map((agent) => (
              <div
                key={agent.agent_id}
                onClick={() => onSelect(agent)}
                className={cn(
                  "relative rounded-md px-3 py-2 cursor-pointer transition-colors group",
                  "hover:bg-accent/50",
                  selectedAgentId === agent.agent_id
                    ? "bg-primary/10 border-l-2 border-primary"
                    : "border-l-2 border-transparent"
                )}
              >
                {/* Agent name */}
                <p className="text-sm font-semibold truncate pr-6">{agent.name}</p>

                {/* Badges row */}
                <div className="flex flex-wrap gap-1 mt-1">
                  <Badge variant="secondary" className="text-xs px-1.5 py-0">
                    {agent.model}
                  </Badge>
                  <Badge variant="outline" className="text-xs px-1.5 py-0">
                    {agent.tool_count} tools
                  </Badge>
                  <Badge
                    className={cn(
                      "text-xs px-1.5 py-0 border-0",
                      MEMORY_BADGE_CLASSES[agent.memory_strategy] ??
                        "bg-muted text-muted-foreground"
                    )}
                  >
                    {agent.memory_strategy}
                  </Badge>
                </div>

                {/* Delete button — absolute positioned top-right */}
                <button
                  aria-label={`Delete ${agent.name}`}
                  onClick={(e) => {
                    e.stopPropagation();
                    setDeleteTarget(agent);
                  }}
                  disabled={deletingId === agent.agent_id}
                  className={cn(
                    "absolute top-2 right-2 p-1 rounded opacity-0 group-hover:opacity-100",
                    "hover:text-destructive transition-opacity",
                    "flex items-center justify-center",
                    selectedAgentId === agent.agent_id && "opacity-100"
                  )}
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            ))}
          </div>
        )}
      </ScrollArea>

      {/* Create Agent Dialog */}
      <CreateAgentDialog
        open={createOpen}
        onOpenChange={setCreateOpen}
        onCreated={(newAgent) => {
          setAgents((prev) => [...prev, newAgent]);
          onAgentsChanged();
          setCreateOpen(false);
        }}
      />

      {/* Delete confirmation */}
      <AlertDialog
        open={!!deleteTarget}
        onOpenChange={(open) => {
          if (!open) setDeleteTarget(null);
        }}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Delete agent?</AlertDialogTitle>
            <AlertDialogDescription>
              This will permanently remove {deleteTarget?.name} and cannot be undone.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Keep Agent</AlertDialogCancel>
            <AlertDialogAction
              onClick={handleDeleteConfirm}
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
            >
              Delete Agent
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </aside>
  );
}
