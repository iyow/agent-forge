// src/components/Sidebar.tsx
import { useEffect, useState } from "react";
import { Plus, Trash2, Users, Bot } from "lucide-react";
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
import type { GroupSummary, Selection } from "@/types/group";
import CreateAgentDialog from "@/components/CreateAgentDialog";
import CreateGroupDialog from "@/components/CreateGroupDialog";

type SidebarView = "agents" | "groups";

interface SidebarProps {
  selection: Selection | null;
  onSelect: (selection: Selection) => void;
  onDataChanged: () => void;
  refreshKey: number;
}

const MEMORY_BADGE_CLASSES: Record<string, string> = {
  none: "bg-muted text-muted-foreground",
  session_only: "bg-blue-500/20 text-blue-400",
  persistent: "bg-green-500/20 text-green-400",
};

const DISPATCH_BADGE_CLASSES: Record<string, string> = {
  parallel: "bg-blue-500/20 text-blue-400",
  serial: "bg-amber-500/20 text-amber-400",
  dependency: "bg-purple-500/20 text-purple-400",
};

export default function Sidebar({
  selection,
  onSelect,
  onDataChanged,
  refreshKey,
}: SidebarProps) {
  const [view, setView] = useState<SidebarView>("agents");
  const [agents, setAgents] = useState<AgentSummary[]>([]);
  const [groups, setGroups] = useState<GroupSummary[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [createAgentOpen, setCreateAgentOpen] = useState(false);
  const [createGroupOpen, setCreateGroupOpen] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<{ kind: "agent"; agent: AgentSummary } | { kind: "group"; group: GroupSummary } | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  // Fetch agents
  useEffect(() => {
    if (view !== "agents") return;
    setIsLoading(true);
    fetch("/agents/")
      .then((r) => r.json())
      .then((data) => setAgents(Array.isArray(data) ? data : []))
      .catch(() => setAgents([]))
      .finally(() => setIsLoading(false));
  }, [refreshKey, view]);

  // Fetch groups
  useEffect(() => {
    if (view !== "groups") return;
    setIsLoading(true);
    fetch("/groups/")
      .then((r) => r.json())
      .then((data) => setGroups(Array.isArray(data) ? data : []))
      .catch(() => setGroups([]))
      .finally(() => setIsLoading(false));
  }, [refreshKey, view]);

  const handleDeleteConfirm = async () => {
    if (!deleteTarget) return;
    const id = deleteTarget.kind === "agent" ? deleteTarget.agent.agent_id : deleteTarget.group.group_id;
    const endpoint = deleteTarget.kind === "agent" ? `/agents/${id}` : `/groups/${id}`;
    setDeletingId(id);
    try {
      await fetch(endpoint, { method: "DELETE" });
      if (deleteTarget.kind === "agent") {
        setAgents((prev) => prev.filter((a) => a.agent_id !== id));
      } else {
        setGroups((prev) => prev.filter((g) => g.group_id !== id));
      }
      onDataChanged();
    } finally {
      setDeletingId(null);
      setDeleteTarget(null);
    }
  };

  const selectedId = selection?.kind === "agent"
    ? selection.agent.agent_id
    : selection?.kind === "group"
      ? selection.group.group_id
      : null;

  return (
    <aside className="w-64 shrink-0 border-r border-border flex flex-col h-full">
      {/* View toggle */}
      <div className="flex items-center gap-1 px-4 pt-3 pb-2 shrink-0">
        <Button
          variant={view === "agents" ? "secondary" : "ghost"}
          size="sm"
          onClick={() => setView("agents")}
          className="flex-1 h-7 text-xs gap-1"
        >
          <Bot className="h-3.5 w-3.5" />
          Agents
        </Button>
        <Button
          variant={view === "groups" ? "secondary" : "ghost"}
          size="sm"
          onClick={() => setView("groups")}
          className="flex-1 h-7 text-xs gap-1"
        >
          <Users className="h-3.5 w-3.5" />
          Groups
        </Button>
      </div>

      {/* Header with create button */}
      <div className="flex items-center justify-between px-4 py-2 shrink-0">
        <span className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
          {view === "agents" ? "Agents" : "Groups"}
        </span>
        <Button
          variant="ghost"
          size="icon"
          aria-label={view === "agents" ? "Create new agent" : "Create new group"}
          onClick={() => view === "agents" ? setCreateAgentOpen(true) : setCreateGroupOpen(true)}
          className="h-7 w-7"
        >
          <Plus className="h-4 w-4" />
        </Button>
      </div>
      <Separator />

      {/* List */}
      <ScrollArea className="flex-1 px-2 py-2">
        {isLoading ? (
          <p className="text-xs text-muted-foreground px-2 py-4">Loading...</p>
        ) : view === "agents" ? (
          agents.length === 0 ? (
            <p className="text-xs text-muted-foreground px-2 py-4 leading-relaxed">
              No agents registered. Click + to create your first agent.
            </p>
          ) : (
            <div className="space-y-1">
              {agents.map((agent) => (
                <div
                  key={agent.agent_id}
                  onClick={() => onSelect({ kind: "agent", agent })}
                  className={cn(
                    "relative rounded-md px-3 py-2 cursor-pointer transition-colors group",
                    "hover:bg-accent/50",
                    selection?.kind === "agent" && selectedId === agent.agent_id
                      ? "bg-primary/10 border-l-2 border-primary"
                      : "border-l-2 border-transparent"
                  )}
                >
                  <p className="text-sm font-semibold truncate pr-6">{agent.name}</p>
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
                        MEMORY_BADGE_CLASSES[agent.memory_strategy] ?? "bg-muted text-muted-foreground"
                      )}
                    >
                      {agent.memory_strategy}
                    </Badge>
                  </div>
                  <button
                    aria-label={`Delete ${agent.name}`}
                    onClick={(e) => {
                      e.stopPropagation();
                      setDeleteTarget({ kind: "agent", agent });
                    }}
                    disabled={deletingId === agent.agent_id}
                    className={cn(
                      "absolute top-2 right-2 p-1 rounded opacity-0 group-hover:opacity-100",
                      "hover:text-destructive transition-opacity",
                      "flex items-center justify-center",
                      selectedId === agent.agent_id && "opacity-100"
                    )}
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}
            </div>
          )
        ) : (
          groups.length === 0 ? (
            <p className="text-xs text-muted-foreground px-2 py-4 leading-relaxed">
              No groups created. Click + to create your first group.
            </p>
          ) : (
            <div className="space-y-1">
              {groups.map((group) => (
                <div
                  key={group.group_id}
                  onClick={() => onSelect({ kind: "group", group })}
                  className={cn(
                    "relative rounded-md px-3 py-2 cursor-pointer transition-colors group/item",
                    "hover:bg-accent/50",
                    selection?.kind === "group" && selectedId === group.group_id
                      ? "bg-primary/10 border-l-2 border-primary"
                      : "border-l-2 border-transparent"
                  )}
                >
                  <p className="text-sm font-semibold truncate pr-6">{group.name}</p>
                  <div className="flex flex-wrap gap-1 mt-1">
                    <Badge variant="outline" className="text-xs px-1.5 py-0">
                      {group.members.length} agents
                    </Badge>
                    <Badge
                      className={cn(
                        "text-xs px-1.5 py-0 border-0",
                        DISPATCH_BADGE_CLASSES[group.dispatch_mode] ?? "bg-muted text-muted-foreground"
                      )}
                    >
                      {group.dispatch_mode}
                    </Badge>
                  </div>
                  <button
                    aria-label={`Delete ${group.name}`}
                    onClick={(e) => {
                      e.stopPropagation();
                      setDeleteTarget({ kind: "group", group });
                    }}
                    disabled={deletingId === group.group_id}
                    className={cn(
                      "absolute top-2 right-2 p-1 rounded opacity-0 group-hover/item:opacity-100",
                      "hover:text-destructive transition-opacity",
                      "flex items-center justify-center",
                      selectedId === group.group_id && "opacity-100"
                    )}
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}
            </div>
          )
        )}
      </ScrollArea>

      {/* Create Agent Dialog */}
      <CreateAgentDialog
        open={createAgentOpen}
        onOpenChange={setCreateAgentOpen}
        onCreated={(newAgent) => {
          setAgents((prev) => [...prev, newAgent]);
          onDataChanged();
          setCreateAgentOpen(false);
        }}
      />

      {/* Create Group Dialog */}
      <CreateGroupDialog
        open={createGroupOpen}
        onOpenChange={setCreateGroupOpen}
        onCreated={(newGroup) => {
          setGroups((prev) => [...prev, newGroup]);
          onDataChanged();
          setCreateGroupOpen(false);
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
            <AlertDialogTitle>
              Delete {deleteTarget?.kind === "agent" ? "agent" : "group"}?
            </AlertDialogTitle>
            <AlertDialogDescription>
              This will permanently remove{" "}
              {deleteTarget?.kind === "agent" ? deleteTarget.agent.name : deleteTarget?.group.name}{" "}
              and cannot be undone.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <AlertDialogAction
              onClick={handleDeleteConfirm}
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
            >
              Delete
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </aside>
  );
}
