// src/components/CreateGroupDialog.tsx
import { useState, useEffect } from "react";
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import { Info, GripVertical, ChevronDown } from "lucide-react";
import type { AgentSummary } from "@/App";
import type { GroupSummary } from "@/types/group";

const DISPATCH_HINTS: Record<string, string> = {
  parallel: "All agents receive the message and respond simultaneously, suitable for brainstorming or gathering diverse perspectives.",
  serial: "Agents take turns responding one by one in order of priority. Each agent can see the previous agents' replies.",
  dependency: "Agents respond based on dependency relationships (depends_on). An agent runs only after its dependencies have finished.",
};

interface CreateGroupDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onCreated: (group: GroupSummary) => void;
}

type DispatchMode = "parallel" | "serial" | "dependency";

interface MemberConfig {
  priority: number;
  depends_on: string[];
}

function DependsOnSelect({
  agentId,
  allSelected,
  dependsOn,
  onChange,
}: {
  agentId: string;
  allSelected: AgentSummary[];
  dependsOn: string[];
  onChange: (deps: string[]) => void;
}) {
  const [open, setOpen] = useState(false);
  const others = allSelected.filter((a) => a.agent_id !== agentId);
  const depSet = new Set(dependsOn);

  const toggle = (id: string) => {
    const next = new Set(depSet);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    onChange(Array.from(next));
  };

  if (others.length === 0) {
    return (
      <p className="text-[11px] text-muted-foreground pl-5">
        No other agents to depend on.
      </p>
    );
  }

  return (
    <div className="pl-5">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className={cn(
          "flex items-center justify-between w-full rounded-md border border-input bg-transparent px-2.5 py-1.5 text-xs",
          "hover:bg-accent/50 transition-colors",
          depSet.size === 0 && "text-muted-foreground"
        )}
      >
        <span className="truncate">
          {depSet.size === 0
            ? "No dependencies (runs immediately)"
            : `Depends on: ${Array.from(depSet).join(", ")}`}
        </span>
        <ChevronDown
          className={cn(
            "h-3 w-3 shrink-0 ml-1.5 transition-transform",
            open && "rotate-180"
          )}
        />
      </button>
      {open && (
        <div className="mt-1 rounded-md border border-border bg-popover shadow-md max-h-28 overflow-y-auto">
          {others.map((a) => (
            <label
              key={a.agent_id}
              className="flex items-center gap-2 px-2.5 py-1.5 hover:bg-accent/50 cursor-pointer transition-colors"
            >
              <input
                type="checkbox"
                checked={depSet.has(a.agent_id)}
                onChange={() => toggle(a.agent_id)}
                className="rounded"
              />
              <span className="text-xs">{a.name}</span>
            </label>
          ))}
        </div>
      )}
    </div>
  );
}

export default function CreateGroupDialog({
  open,
  onOpenChange,
  onCreated,
}: CreateGroupDialogProps) {
  const [name, setName] = useState("");
  const [agents, setAgents] = useState<AgentSummary[]>([]);
  const [selectedAgentIds, setSelectedAgentIds] = useState<Set<string>>(new Set());
  const [dispatchMode, setDispatchMode] = useState<DispatchMode>("parallel");
  const [maxRounds, setMaxRounds] = useState(10);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  // Per-member config: priority (serial) and depends_on (dependency)
  const [memberConfigs, setMemberConfigs] = useState<Record<string, MemberConfig>>({});

  useEffect(() => {
    if (!open) return;
    fetch("/agents/")
      .then((r) => r.json())
      .then((data) => setAgents(Array.isArray(data) ? data : []))
      .catch(() => setAgents([]));
  }, [open]);

  const toggleAgent = (agentId: string) => {
    setSelectedAgentIds((prev) => {
      const next = new Set(prev);
      if (next.has(agentId)) {
        next.delete(agentId);
      } else {
        next.add(agentId);
      }
      return next;
    });
    // Ensure config entry exists for newly selected agents
    setMemberConfigs((prev) => {
      if (prev[agentId]) return prev;
      return { ...prev, [agentId]: { priority: 0, depends_on: [] } };
    });
  };

  const updateMemberConfig = (agentId: string, updates: Partial<MemberConfig>) => {
    setMemberConfigs((prev) => ({
      ...prev,
      [agentId]: { ...(prev[agentId] ?? { priority: 0, depends_on: [] }), ...updates },
    }));
  };

  const handleCreate = async () => {
    if (!name.trim()) {
      setError("Group name is required.");
      return;
    }
    if (selectedAgentIds.size === 0) {
      setError("Select at least one agent.");
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const resp = await fetch("/groups/", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: name.trim(),
          members: Array.from(selectedAgentIds).map((agent_id) => {
            const cfg = memberConfigs[agent_id] ?? { priority: 0, depends_on: [] };
            return {
              agent_id,
              receive_strategy: "mention_only",
              visibility: "received_only",
              priority: dispatchMode === "serial" ? cfg.priority : 0,
              depends_on: dispatchMode === "dependency" ? cfg.depends_on : [],
            };
          }),
          dispatch_mode: dispatchMode,
          max_rounds: maxRounds,
        }),
      });
      if (resp.status === 201) {
        const group: GroupSummary = await resp.json();
        onCreated(group);
        resetForm();
      } else {
        const body = await resp.json().catch(() => null);
        setError(body?.detail ?? "Failed to create group.");
      }
    } catch {
      setError("Network error. Is the server running?");
    } finally {
      setLoading(false);
    }
  };

  const resetForm = () => {
    setName("");
    setSelectedAgentIds(new Set());
    setDispatchMode("parallel");
    setMaxRounds(10);
    setMemberConfigs({});
    setError(null);
  };

  return (
    <Dialog
      open={open}
      onOpenChange={(o) => {
        if (!o) resetForm();
        onOpenChange(o);
      }}
    >
      <DialogContent className="max-w-[480px]">
        <DialogHeader>
          <DialogTitle>Create Group Chat</DialogTitle>
        </DialogHeader>

        <div className="space-y-4">
          {/* Group name */}
          <div>
            <label className="text-sm font-medium mb-1.5 block">Group Name</label>
            <Input
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Research Team"
            />
          </div>

          {/* Agent selection */}
          <div>
            <label className="text-sm font-medium mb-1.5 block">
              Select Agents ({selectedAgentIds.size} selected)
            </label>
            <div className="border border-border rounded-md max-h-40 overflow-y-auto">
              {agents.length === 0 ? (
                <p className="text-xs text-muted-foreground p-3">No agents available.</p>
              ) : (
                agents.map((agent) => (
                  <label
                    key={agent.agent_id}
                    className="flex items-center gap-2 px-3 py-2 hover:bg-accent/50 cursor-pointer transition-colors"
                  >
                    <input
                      type="checkbox"
                      checked={selectedAgentIds.has(agent.agent_id)}
                      onChange={() => toggleAgent(agent.agent_id)}
                      className="rounded"
                    />
                    <span className="text-sm flex-1 truncate">{agent.name}</span>
                    <span className="text-xs text-muted-foreground">{agent.model}</span>
                  </label>
                ))
              )}
            </div>
          </div>

          {/* Dispatch mode */}
          <div>
            <label className="text-sm font-medium mb-1.5 block">Dispatch Mode</label>
            <div className="flex gap-1">
              {(["parallel", "serial", "dependency"] as const).map((mode) => (
                <Button
                  key={mode}
                  type="button"
                  variant={dispatchMode === mode ? "secondary" : "ghost"}
                  size="sm"
                  onClick={() => setDispatchMode(mode)}
                  className={cn("flex-1 text-xs", dispatchMode === mode && "ring-1 ring-primary")}
                >
                  {mode}
                </Button>
              ))}
            </div>
            <p className="flex items-start gap-1.5 mt-1.5 text-xs text-muted-foreground">
              <Info className="size-3.5 shrink-0 mt-0.5" />
              <span>{DISPATCH_HINTS[dispatchMode]}</span>
            </p>
          </div>

          {/* Per-member config: Priority (serial) or Dependencies (dependency) */}
          {dispatchMode !== "parallel" && selectedAgentIds.size > 0 && (
            <div>
              <label className="text-sm font-medium mb-1.5 block">
                {dispatchMode === "serial" ? "Agent Priority" : "Agent Dependencies"}
              </label>
              <p className="flex items-start gap-1.5 mb-2 text-xs text-muted-foreground">
                <Info className="size-3.5 shrink-0 mt-0.5" />
                <span>
                  {dispatchMode === "serial"
                    ? "Lower number = higher priority. Agents respond in ascending priority order."
                    : "Select which agents must finish before each agent can run."}
                </span>
              </p>
              <div className="border border-border rounded-md divide-y divide-border">
                {agents
                  .filter((a) => selectedAgentIds.has(a.agent_id))
                  .map((agent) => {
                    const cfg = memberConfigs[agent.agent_id] ?? { priority: 0, depends_on: [] };
                    return (
                      <div key={agent.agent_id} className="px-3 py-2 space-y-1.5">
                        <div className="flex items-center gap-2">
                          <GripVertical className="h-3.5 w-3.5 text-muted-foreground/50" />
                          <span className="text-sm font-medium flex-1 truncate">{agent.name}</span>

                          {dispatchMode === "serial" && (
                            <div className="flex items-center gap-1.5">
                              <span className="text-xs text-muted-foreground">Priority</span>
                              <Input
                                type="number"
                                min={0}
                                max={99}
                                value={cfg.priority}
                                onChange={(e) =>
                                  updateMemberConfig(agent.agent_id, {
                                    priority: parseInt(e.target.value) || 0,
                                  })
                                }
                                className="w-16 h-7 text-xs text-center"
                              />
                            </div>
                          )}
                        </div>

                        {dispatchMode === "dependency" && (
                          <DependsOnSelect
                            agentId={agent.agent_id}
                            allSelected={agents.filter((a) => selectedAgentIds.has(a.agent_id))}
                            dependsOn={cfg.depends_on}
                            onChange={(deps) =>
                              updateMemberConfig(agent.agent_id, { depends_on: deps })
                            }
                          />
                        )}
                      </div>
                    );
                  })}
              </div>
            </div>
          )}

          {/* Max rounds */}
          <div>
            <label className="text-sm font-medium mb-1.5 block">Max Rounds</label>
            <div className="flex items-center gap-3">
              <Input
                type="number"
                min={1}
                max={100}
                value={maxRounds}
                onChange={(e) => setMaxRounds(parseInt(e.target.value) || 10)}
                className="w-24"
              />
            </div>
            <p className="flex items-start gap-1.5 mt-1.5 text-xs text-muted-foreground">
              <Info className="size-3.5 shrink-0 mt-0.5" />
              <span>The maximum number of conversation rounds. Each round, all eligible agents reply once. The chat stops when this limit is reached.</span>
            </p>
          </div>
        </div>

        {error && (
          <p className="text-destructive text-sm">{error}</p>
        )}

        <DialogFooter>
          <Button
            variant="ghost"
            onClick={() => {
              resetForm();
              onOpenChange(false);
            }}
            disabled={loading}
          >
            Cancel
          </Button>
          <Button onClick={handleCreate} disabled={loading || !name.trim() || selectedAgentIds.size === 0}>
            {loading ? "Creating..." : "Create Group"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
