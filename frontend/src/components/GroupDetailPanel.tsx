// src/components/GroupDetailPanel.tsx
import { useState, useEffect } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { MessageCircle, Clock, Settings2, Pencil, Save, X, Info, GripVertical, ChevronDown } from "lucide-react";
import { cn } from "@/lib/utils";
import type { GroupSummary, GroupDetail, GroupMember } from "@/types/group";
import { useGroupSSEChat } from "@/hooks/useGroupSSEChat";
import GroupChatTab from "@/components/GroupChatTab";
import GroupHistoryTab from "@/components/GroupHistoryTab";
import { AgentAvatar } from "@/components/GroupMemberBadge";

// --- dispatch mode labels ---
const DISPATCH_LABELS: Record<string, { label: string; desc: string }> = {
  parallel: { label: "Parallel", desc: "All agents receive the message and respond simultaneously" },
  serial: { label: "Serial", desc: "Agents respond one by one in priority order; each sees prior replies" },
  dependency: { label: "Dependency", desc: "Agents run after their declared dependencies finish" },
};

const RECEIVE_OPTIONS = [
  { value: "all", label: "All", desc: "Receives all messages" },
  { value: "mention_only", label: "Mention", desc: "Only receives @mentions" },
  { value: "keyword", label: "Keyword", desc: "Only receives keyword matches" },
  { value: "none", label: "None", desc: "Observer only, does not receive messages" },
] as const;

const VISIBILITY_OPTIONS = [
  { value: "full", label: "Full", desc: "Sees the full conversation history" },
  { value: "received_only", label: "Received", desc: "Only sees messages it received" },
  { value: "summary", label: "Summary", desc: "Sees a summarized version of history" },
] as const;

// --- Strategy button group ---

function StrategyGroup<T extends string>({
  label,
  options,
  value,
  onChange,
}: {
  label: string;
  options: readonly { value: T; label: string; desc: string }[];
  value: T;
  onChange: (v: T) => void;
}) {
  const current = options.find((o) => o.value === value);
  return (
    <div>
      <span className="text-xs text-muted-foreground">{label}</span>
      <div className="flex gap-0.5 mt-1">
        {options.map((opt) => (
          <Button
            key={opt.value}
            type="button"
            variant={value === opt.value ? "secondary" : "ghost"}
            size="sm"
            onClick={() => onChange(opt.value)}
            className={cn(
              "h-6 px-2 text-[11px]",
              value === opt.value && "ring-1 ring-primary"
            )}
          >
            {opt.label}
          </Button>
        ))}
      </div>
      {current && (
        <p className="text-[11px] text-muted-foreground mt-1">{current.desc}</p>
      )}
    </div>
  );
}

// --- Member detail card ---

function MemberCard({
  member,
  allAgentIds,
  groupId,
  onMemberUpdated,
}: {
  member: GroupMember;
  allAgentIds: string[];
  groupId: string;
  onMemberUpdated: (agentId: string, updates: Partial<GroupMember>) => void;
}) {
  const [keywordsInput, setKeywordsInput] = useState(member.keywords.join(", "));

  const updateField = async (field: string, value: unknown) => {
    onMemberUpdated(member.agent_id, { [field]: value });
    try {
      await fetch(`/groups/${groupId}/members/${member.agent_id}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ [field]: value }),
      });
    } catch {
      // Revert on failure would need more state; for v1 this is acceptable
    }
  };

  const saveKeywords = () => {
    const keywords = keywordsInput.split(",").map((k) => k.trim()).filter(Boolean);
    updateField("keywords", keywords);
  };

  return (
    <div className="rounded-lg border border-border bg-card p-3 space-y-2.5">
      <div className="flex items-center gap-2">
        <AgentAvatar agentId={member.agent_id} allAgentIds={allAgentIds} />
        <span className="text-sm font-medium truncate">{member.agent_id}</span>
        {member.priority !== 0 && (
          <Badge variant="outline" className="text-[10px] ml-auto">
            Priority {member.priority}
          </Badge>
        )}
      </div>

      <StrategyGroup
        label="Receive Strategy"
        options={RECEIVE_OPTIONS}
        value={member.receive_strategy}
        onChange={(v) => updateField("receive_strategy", v)}
      />

      {member.receive_strategy === "keyword" && (
        <div className="pl-0.5">
          <span className="text-[11px] text-muted-foreground">Keywords</span>
          <div className="flex gap-1.5 mt-1">
            <Input
              value={keywordsInput}
              onChange={(e) => setKeywordsInput(e.target.value)}
              onBlur={saveKeywords}
              onKeyDown={(e) => { if (e.key === "Enter") saveKeywords(); }}
              placeholder="keyword1, keyword2, ..."
              className="h-7 text-xs flex-1"
            />
          </div>
          <p className="text-[11px] text-muted-foreground mt-1">
            Comma-separated. Agent only receives messages containing these keywords.
          </p>
        </div>
      )}

      <StrategyGroup
        label="Visibility"
        options={VISIBILITY_OPTIONS}
        value={member.visibility}
        onChange={(v) => updateField("visibility", v)}
      />

      {member.depends_on.length > 0 && (
        <div className="text-xs">
          <span className="text-muted-foreground">Depends on: </span>
          <span>{member.depends_on.join(", ")}</span>
        </div>
      )}
    </div>
  );
}

// --- Info tab (editable group config) ---

const DISPATCH_MODE_OPTIONS = [
  { value: "parallel", label: "Parallel" },
  { value: "serial", label: "Serial" },
  { value: "dependency", label: "Dependency" },
] as const;

interface GroupDraft {
  name: string;
  dispatch_mode: string;
  max_rounds: number;
  max_agent_depth: number;
}

interface MemberConfigDraft {
  priority: number;
  depends_on: string[];
}

function EditDependsOnSelect({
  agentId,
  allMembers,
  dependsOn,
  onChange,
}: {
  agentId: string;
  allMembers: GroupMember[];
  dependsOn: string[];
  onChange: (deps: string[]) => void;
}) {
  const [open, setOpen] = useState(false);
  const others = allMembers.filter((m) => m.agent_id !== agentId);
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
          {others.map((m) => (
            <label
              key={m.agent_id}
              className="flex items-center gap-2 px-2.5 py-1.5 hover:bg-accent/50 cursor-pointer transition-colors"
            >
              <input
                type="checkbox"
                checked={depSet.has(m.agent_id)}
                onChange={() => toggle(m.agent_id)}
                className="rounded"
              />
              <span className="text-xs">{m.agent_id}</span>
            </label>
          ))}
        </div>
      )}
    </div>
  );
}

function GroupInfoTab({
  group,
  onMemberUpdated,
  onGroupUpdated,
}: {
  group: GroupDetail;
  onMemberUpdated: (agentId: string, updates: Partial<GroupMember>) => void;
  onGroupUpdated: (updated: GroupDetail) => void;
}) {
  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [draft, setDraft] = useState<GroupDraft>({
    name: group.name,
    dispatch_mode: group.dispatch_mode,
    max_rounds: group.max_rounds,
    max_agent_depth: group.max_agent_depth,
  });
  const [memberDrafts, setMemberDrafts] = useState<Record<string, MemberConfigDraft>>({});

  // Sync draft when group changes externally
  useEffect(() => {
    if (!editing) {
      setDraft({
        name: group.name,
        dispatch_mode: group.dispatch_mode,
        max_rounds: group.max_rounds,
        max_agent_depth: group.max_agent_depth,
      });
    }
  }, [group, editing]);

  const dispatch = DISPATCH_LABELS[group.dispatch_mode] ?? {
    label: group.dispatch_mode,
    desc: "",
  };
  const allAgentIds = group.members.map((m) => m.agent_id);

  const handleEdit = () => {
    setDraft({
      name: group.name,
      dispatch_mode: group.dispatch_mode,
      max_rounds: group.max_rounds,
      max_agent_depth: group.max_agent_depth,
    });
    // Initialize member config drafts from current member data
    const configs: Record<string, MemberConfigDraft> = {};
    for (const m of group.members) {
      configs[m.agent_id] = { priority: m.priority, depends_on: [...m.depends_on] };
    }
    setMemberDrafts(configs);
    setEditing(true);
    setError(null);
  };

  const handleCancel = () => {
    setEditing(false);
    setError(null);
  };

  const handleSave = async () => {
    // Build patch with only changed fields
    const patch: Record<string, unknown> = {};
    if (draft.name.trim() !== group.name) patch.name = draft.name.trim();
    if (draft.dispatch_mode !== group.dispatch_mode) patch.dispatch_mode = draft.dispatch_mode;
    if (draft.max_rounds !== group.max_rounds) patch.max_rounds = draft.max_rounds;
    if (draft.max_agent_depth !== group.max_agent_depth) patch.max_agent_depth = draft.max_agent_depth;

    if (patch.name !== undefined && (patch.name as string).length === 0) {
      setError("Group name cannot be empty.");
      return;
    }

    setSaving(true);
    setError(null);
    try {
      // Save group-level changes
      if (Object.keys(patch).length > 0) {
        const resp = await fetch(`/groups/${group.group_id}`, {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(patch),
        });
        if (!resp.ok) {
          const body = await resp.json().catch(() => null);
          setError(body?.detail ?? "Failed to update group.");
          setSaving(false);
          return;
        }
      }

      // Save per-member priority/depends_on changes
      const memberUpdates: Promise<Response>[] = [];
      for (const m of group.members) {
        const cfg = memberDrafts[m.agent_id];
        if (!cfg) continue;
        const memberPatch: Record<string, unknown> = {};
        if (draft.dispatch_mode === "serial" && cfg.priority !== m.priority) {
          memberPatch.priority = cfg.priority;
        }
        if (draft.dispatch_mode === "dependency") {
          const oldDeps = JSON.stringify([...m.depends_on].sort());
          const newDeps = JSON.stringify([...cfg.depends_on].sort());
          if (oldDeps !== newDeps) {
            memberPatch.depends_on = cfg.depends_on;
          }
        }
        // Reset priority when switching away from serial
        if (draft.dispatch_mode !== "serial" && m.priority !== 0) {
          memberPatch.priority = 0;
        }
        // Reset depends_on when switching away from dependency
        if (draft.dispatch_mode !== "dependency" && m.depends_on.length > 0) {
          memberPatch.depends_on = [];
        }
        if (Object.keys(memberPatch).length > 0) {
          memberUpdates.push(
            fetch(`/groups/${group.group_id}/members/${m.agent_id}`, {
              method: "PUT",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify(memberPatch),
            })
          );
        }
      }
      await Promise.all(memberUpdates);

      // Refresh group detail
      const refreshResp = await fetch(`/groups/${group.group_id}`);
      if (refreshResp.ok) {
        const updated = await refreshResp.json();
        onGroupUpdated(updated);
      }
      setEditing(false);
    } catch {
      setError("Network error. Is the server running?");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-5 overflow-y-auto h-full pr-1">
      {/* Group config */}
      <section>
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-sm font-semibold">Group Configuration</h3>
          {!editing ? (
            <Button variant="ghost" size="sm" onClick={handleEdit} className="h-7 gap-1.5 text-xs">
              <Pencil className="h-3 w-3" />
              Edit
            </Button>
          ) : (
            <div className="flex gap-1.5">
              <Button variant="ghost" size="sm" onClick={handleCancel} disabled={saving} className="h-7 gap-1.5 text-xs">
                <X className="h-3 w-3" />
                Cancel
              </Button>
              <Button size="sm" onClick={handleSave} disabled={saving} className="h-7 gap-1.5 text-xs">
                <Save className="h-3 w-3" />
                {saving ? "Saving..." : "Save"}
              </Button>
            </div>
          )}
        </div>

        {error && (
          <p className="text-destructive text-xs mb-3">{error}</p>
        )}

        {!editing ? (
          /* ---- Read-only view ---- */
          <div className="grid grid-cols-2 gap-3">
            <div className="rounded-lg border border-border bg-card p-3">
              <p className="text-xs text-muted-foreground mb-1">Group Name</p>
              <p className="text-sm font-medium">{group.name}</p>
            </div>
            <div className="rounded-lg border border-border bg-card p-3">
              <p className="text-xs text-muted-foreground mb-1">Dispatch Mode</p>
              <p className="text-sm font-medium">{dispatch.label}</p>
              <p className="text-xs text-muted-foreground mt-1">{dispatch.desc}</p>
            </div>
            <div className="rounded-lg border border-border bg-card p-3">
              <p className="text-xs text-muted-foreground mb-1">Max Rounds</p>
              <p className="text-sm font-medium">{group.max_rounds}</p>
              <p className="text-xs text-muted-foreground mt-1">
                Each round all eligible agents reply once
              </p>
            </div>
            <div className="rounded-lg border border-border bg-card p-3">
              <p className="text-xs text-muted-foreground mb-1">Max Agent Depth</p>
              <p className="text-sm font-medium">{group.max_agent_depth}</p>
              <p className="text-xs text-muted-foreground mt-1">
                Max tool-call steps per agent per round
              </p>
            </div>
            <div className="rounded-lg border border-border bg-card p-3 col-span-2">
              <p className="text-xs text-muted-foreground mb-1">Created</p>
              <p className="text-sm font-medium">
                {new Date(group.created_at).toLocaleString()}
              </p>
            </div>
          </div>
        ) : (
          /* ---- Edit view ---- */
          <div className="space-y-4">
            {/* Group Name */}
            <div>
              <label className="text-xs text-muted-foreground mb-1 block">Group Name</label>
              <Input
                value={draft.name}
                onChange={(e) => setDraft((d) => ({ ...d, name: e.target.value }))}
                className="h-8 text-sm"
              />
            </div>

            {/* Dispatch Mode */}
            <div>
              <label className="text-xs text-muted-foreground mb-1.5 block">Dispatch Mode</label>
              <div className="flex gap-1">
                {DISPATCH_MODE_OPTIONS.map((opt) => (
                  <Button
                    key={opt.value}
                    type="button"
                    variant={draft.dispatch_mode === opt.value ? "secondary" : "ghost"}
                    size="sm"
                    onClick={() => setDraft((d) => ({ ...d, dispatch_mode: opt.value }))}
                    className={cn(
                      "flex-1 text-xs",
                      draft.dispatch_mode === opt.value && "ring-1 ring-primary"
                    )}
                  >
                    {opt.label}
                  </Button>
                ))}
              </div>
              {DISPATCH_LABELS[draft.dispatch_mode] && (
                <p className="flex items-start gap-1.5 mt-1.5 text-xs text-muted-foreground">
                  <Info className="size-3.5 shrink-0 mt-0.5" />
                  <span>{DISPATCH_LABELS[draft.dispatch_mode].desc}</span>
                </p>
              )}
            </div>

            {/* Per-member config: Priority (serial) or Dependencies (dependency) */}
            {draft.dispatch_mode !== "parallel" && group.members.length > 0 && (
              <div>
                <label className="text-xs text-muted-foreground mb-1.5 block">
                  {draft.dispatch_mode === "serial" ? "Agent Priority" : "Agent Dependencies"}
                </label>
                <p className="flex items-start gap-1.5 mb-2 text-[11px] text-muted-foreground">
                  <Info className="size-3.5 shrink-0 mt-0.5" />
                  <span>
                    {draft.dispatch_mode === "serial"
                      ? "Lower number = higher priority. Agents respond in ascending priority order."
                      : "Select which agents must finish before each agent can run."}
                  </span>
                </p>
                <div className="border border-border rounded-md divide-y divide-border">
                  {group.members.map((member) => {
                    const cfg = memberDrafts[member.agent_id] ?? { priority: member.priority, depends_on: [...member.depends_on] };
                    return (
                      <div key={member.agent_id} className="px-3 py-2 space-y-1.5">
                        <div className="flex items-center gap-2">
                          <GripVertical className="h-3.5 w-3.5 text-muted-foreground/50" />
                          <span className="text-sm font-medium flex-1 truncate">{member.agent_id}</span>
                          {draft.dispatch_mode === "serial" && (
                            <div className="flex items-center gap-1.5">
                              <span className="text-xs text-muted-foreground">Priority</span>
                              <Input
                                type="number"
                                min={0}
                                max={99}
                                value={cfg.priority}
                                onChange={(e) => {
                                  const val = parseInt(e.target.value) || 0;
                                  setMemberDrafts((prev) => ({
                                    ...prev,
                                    [member.agent_id]: { ...cfg, priority: val },
                                  }));
                                }}
                                className="w-16 h-7 text-xs text-center"
                              />
                            </div>
                          )}
                        </div>
                        {draft.dispatch_mode === "dependency" && (
                          <EditDependsOnSelect
                            agentId={member.agent_id}
                            allMembers={group.members}
                            dependsOn={cfg.depends_on}
                            onChange={(deps) => {
                              setMemberDrafts((prev) => ({
                                ...prev,
                                [member.agent_id]: { ...cfg, depends_on: deps },
                              }));
                            }}
                          />
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>
            )}

            {/* Max Rounds */}
            <div>
              <label className="text-xs text-muted-foreground mb-1 block">Max Rounds</label>
              <Input
                type="number"
                min={1}
                max={100}
                value={draft.max_rounds}
                onChange={(e) =>
                  setDraft((d) => ({ ...d, max_rounds: parseInt(e.target.value) || 1 }))
                }
                className="w-24 h-8 text-sm"
              />
            </div>

            {/* Max Agent Depth */}
            <div>
              <label className="text-xs text-muted-foreground mb-1 block">Max Agent Depth</label>
              <Input
                type="number"
                min={1}
                max={50}
                value={draft.max_agent_depth}
                onChange={(e) =>
                  setDraft((d) => ({ ...d, max_agent_depth: parseInt(e.target.value) || 1 }))
                }
                className="w-24 h-8 text-sm"
              />
              <p className="text-xs text-muted-foreground mt-1">
                Max tool-call steps per agent per round
              </p>
            </div>
          </div>
        )}
      </section>

      {/* Members */}
      <section>
        <h3 className="text-sm font-semibold mb-3">
          Members ({group.members.length})
        </h3>
        <div className="space-y-2">
          {group.members.map((member) => (
            <MemberCard
              key={member.agent_id}
              member={member}
              allAgentIds={allAgentIds}
              groupId={group.group_id}
              onMemberUpdated={onMemberUpdated}
            />
          ))}
        </div>
      </section>
    </div>
  );
}

// --- Main ---

interface GroupDetailPanelProps {
  group: GroupSummary;
}

export default function GroupDetailPanel({ group }: GroupDetailPanelProps) {
  const chatState = useGroupSSEChat();
  const [detail, setDetail] = useState<GroupDetail | null>(null);

  useEffect(() => {
    fetch(`/groups/${group.group_id}`)
      .then((r) => r.json())
      .then((data) => setDetail(data))
      .catch(() => setDetail(null));
  }, [group.group_id]);

  const displayGroup = detail ?? group;

  const handleGroupUpdated = (updated: GroupDetail) => {
    setDetail(updated);
  };

  const handleMemberUpdated = (agentId: string, updates: Partial<GroupMember>) => {
    setDetail((prev) => {
      if (!prev) return prev;
      return {
        ...prev,
        members: prev.members.map((m) =>
          m.agent_id === agentId ? { ...m, ...updates } : m
        ),
      };
    });
  };

  return (
    <div className="flex flex-col h-full">
      {/* Panel header */}
      <div className="flex items-center gap-3 px-6 py-4 border-b border-border shrink-0">
        <h2 className="text-xl font-semibold truncate">{displayGroup.name}</h2>
        <Badge variant="outline">{displayGroup.members.length} agents</Badge>
        <Badge variant="secondary">{displayGroup.dispatch_mode}</Badge>
      </div>

      {/* Tabs */}
      <Tabs defaultValue="chat" className="flex flex-col flex-1 overflow-hidden px-6 py-4">
        <TabsList className="shrink-0 self-start">
          <TabsTrigger value="chat">
            <MessageCircle className="h-3.5 w-3.5" />
            Chat
          </TabsTrigger>
          <TabsTrigger value="history">
            <Clock className="h-3.5 w-3.5" />
            History
          </TabsTrigger>
          <TabsTrigger value="info">
            <Settings2 className="h-3.5 w-3.5" />
            Info
          </TabsTrigger>
        </TabsList>

        <TabsContent value="chat" className="flex-1 mt-4 overflow-hidden">
          <GroupChatTab group={displayGroup} chatState={chatState} />
        </TabsContent>

        <TabsContent value="history" className="flex-1 mt-4 overflow-hidden">
          <GroupHistoryTab group={displayGroup} />
        </TabsContent>

        <TabsContent value="info" className="flex-1 mt-4 overflow-hidden">
          <GroupInfoTab group={displayGroup} onMemberUpdated={handleMemberUpdated} onGroupUpdated={handleGroupUpdated} />
        </TabsContent>
      </Tabs>
    </div>
  );
}
