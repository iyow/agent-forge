// src/components/AgentInfoTab.tsx
import { useState, useEffect, useCallback } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import {
  Pencil,
  Save,
  X,
  ChevronDown,
  ChevronRight,
  Info,
  Wrench,
  Brain,
  Cpu,
  Settings2,
} from "lucide-react";
import { cn } from "@/lib/utils";
import type { AgentSummary } from "@/App";

/* ---------- types ---------- */

interface MemoryConfig {
  strategy: string;
  vector_store: string;
  extraction_model: string | null;
  embedder: string | null;
}

interface AgentDetail {
  agent_id: string;
  name: string;
  model: string;
  system_prompt: string;
  tools: string[];
  memory: MemoryConfig;
  max_steps: number;
  schema_version: string;
  base_url: string | null;
  api_key_env: string | null;
  headers: Record<string, string> | null;
}

/* ---------- helpers ---------- */

function Hint({ children }: { children: React.ReactNode }) {
  return (
    <p className="flex items-start gap-1.5 mt-1 text-[11px] text-muted-foreground leading-relaxed">
      <Info className="size-3 shrink-0 mt-0.5" />
      <span>{children}</span>
    </p>
  );
}

function FieldLabel({ children }: { children: React.ReactNode }) {
  return (
    <label className="text-xs text-muted-foreground mb-1 block">{children}</label>
  );
}

function ConfigCard({
  label,
  value,
  desc,
}: {
  label: string;
  value: React.ReactNode;
  desc?: string;
}) {
  return (
    <div className="rounded-lg border border-border bg-card p-3">
      <p className="text-xs text-muted-foreground mb-1">{label}</p>
      <p className="text-sm font-medium">{value}</p>
      {desc && <p className="text-xs text-muted-foreground mt-1">{desc}</p>}
    </div>
  );
}

function ButtonGroup<T extends string>({
  options,
  value,
  onChange,
}: {
  options: readonly { value: T; label: string }[];
  value: T;
  onChange: (v: T) => void;
}) {
  return (
    <div className="flex gap-1">
      {options.map((opt) => (
        <Button
          key={opt.value}
          type="button"
          variant={value === opt.value ? "secondary" : "ghost"}
          size="sm"
          onClick={() => onChange(opt.value)}
          className={cn(
            "flex-1 text-xs",
            value === opt.value && "ring-1 ring-primary"
          )}
        >
          {opt.label}
        </Button>
      ))}
    </div>
  );
}

function ToolMultiSelect({
  available,
  selected,
  onToggle,
}: {
  available: string[];
  selected: Set<string>;
  onToggle: (tool: string) => void;
}) {
  const [open, setOpen] = useState(false);

  return (
    <div className="relative">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className={cn(
          "flex items-center justify-between w-full rounded-md border border-input bg-transparent px-3 py-2 text-sm",
          "hover:bg-accent/50 transition-colors",
          selected.size === 0 && "text-muted-foreground"
        )}
      >
        <span className="truncate">
          {selected.size === 0
            ? "Select tools..."
            : Array.from(selected).join(", ")}
        </span>
        <ChevronDown
          className={cn(
            "h-3.5 w-3.5 shrink-0 ml-2 transition-transform",
            open && "rotate-180"
          )}
        />
      </button>

      {open && (
        <div className="absolute z-10 mt-1 w-full rounded-md border border-border bg-popover shadow-md max-h-40 overflow-y-auto">
          {available.length === 0 ? (
            <p className="text-xs text-muted-foreground p-3">
              No tools registered.
            </p>
          ) : (
            available.map((tool) => (
              <label
                key={tool}
                className="flex items-center gap-2 px-3 py-1.5 hover:bg-accent/50 cursor-pointer transition-colors"
              >
                <input
                  type="checkbox"
                  checked={selected.has(tool)}
                  onChange={() => onToggle(tool)}
                  className="rounded"
                />
                <span className="text-sm">{tool}</span>
              </label>
            ))
          )}
        </div>
      )}
    </div>
  );
}

/* ---------- constants ---------- */

const MEMORY_OPTIONS = [
  { value: "none" as const, label: "None" },
  { value: "session_only" as const, label: "Session" },
  { value: "persistent" as const, label: "Persistent" },
];

const MEMORY_HINTS: Record<string, string> = {
  none: "No memory — each conversation starts fresh with no history",
  session_only:
    "In-memory only — history kept during the session, cleared on restart",
  persistent:
    "Long-term memory via vector store — facts extracted and recalled across sessions",
};

const VECTOR_OPTIONS = [
  { value: "chroma" as const, label: "ChromaDB" },
  { value: "qdrant" as const, label: "Qdrant" },
];

/* ---------- main component ---------- */

interface AgentInfoTabProps {
  agent: AgentSummary;
  onAgentUpdated?: (updated: AgentSummary) => void;
}

export default function AgentInfoTab({ agent, onAgentUpdated }: AgentInfoTabProps) {
  const [detail, setDetail] = useState<AgentDetail | null>(null);
  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [advancedOpen, setAdvancedOpen] = useState(false);
  const [availableTools, setAvailableTools] = useState<string[]>([]);

  // Editable draft state
  const [draft, setDraft] = useState<AgentDetail | null>(null);

  // Fetch full agent detail
  const fetchDetail = useCallback(() => {
    fetch(`/agents/${agent.agent_id}`)
      .then((r) => r.json())
      .then((data) => {
        setDetail(data);
        setDraft(data);
      })
      .catch(() => setDetail(null));
  }, [agent.agent_id]);

  useEffect(() => {
    fetchDetail();
  }, [fetchDetail]);

  useEffect(() => {
    fetch("/agents/tools")
      .then((r) => r.json())
      .then((data) => setAvailableTools(Array.isArray(data) ? data : []))
      .catch(() => setAvailableTools([]));
  }, []);

  const updateDraft = (updates: Partial<AgentDetail>) => {
    setDraft((prev) => (prev ? { ...prev, ...updates } : prev));
  };

  const updateMemory = (updates: Partial<MemoryConfig>) => {
    setDraft((prev) =>
      prev ? { ...prev, memory: { ...prev.memory, ...updates } } : prev
    );
  };

  const startEditing = () => {
    setDraft(detail);
    setEditing(true);
  };

  const cancelEditing = () => {
    setDraft(detail);
    setEditing(false);
  };

  const saveChanges = async () => {
    if (!draft) return;
    setSaving(true);
    try {
      const body: Record<string, unknown> = {};
      if (detail && draft.name !== detail.name) body.name = draft.name;
      if (detail && draft.model !== detail.model) body.model = draft.model;
      if (detail && draft.system_prompt !== detail.system_prompt)
        body.system_prompt = draft.system_prompt;
      if (
        detail &&
        JSON.stringify(draft.tools) !== JSON.stringify(detail.tools)
      )
        body.tools = draft.tools;
      if (detail && draft.max_steps !== detail.max_steps)
        body.max_steps = draft.max_steps;
      if (detail && draft.memory.strategy !== detail.memory.strategy)
        body.memory_strategy = draft.memory.strategy;
      if (detail && draft.memory.vector_store !== detail.memory.vector_store)
        body.vector_store = draft.memory.vector_store;
      if (detail && draft.base_url !== detail.base_url)
        body.base_url = draft.base_url;
      if (detail && draft.api_key_env !== detail.api_key_env)
        body.api_key_env = draft.api_key_env;
      if (
        detail &&
        JSON.stringify(draft.headers) !== JSON.stringify(detail.headers)
      )
        body.headers = draft.headers;
      if (
        detail &&
        draft.memory.extraction_model !== detail.memory.extraction_model
      )
        body.extraction_model = draft.memory.extraction_model;
      if (detail && draft.memory.embedder !== detail.memory.embedder)
        body.embedder = draft.memory.embedder;

      // Skip if nothing changed
      if (Object.keys(body).length === 0) {
        setEditing(false);
        return;
      }

      const resp = await fetch(`/agents/${agent.agent_id}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });

      if (!resp.ok) {
        const err = await resp.json();
        throw new Error(err?.error?.message || "Update failed");
      }

      const updated = await resp.json();
      setDetail(updated);
      setDraft(updated);
      setEditing(false);

      // Notify parent of summary-level changes
      if (onAgentUpdated) {
        onAgentUpdated({
          agent_id: updated.agent_id,
          name: updated.name,
          model: updated.model,
          tool_count: updated.tools?.length ?? 0,
          memory_strategy: updated.memory?.strategy ?? "none",
        });
      }
    } catch (err) {
      console.error("Failed to update agent:", err);
    } finally {
      setSaving(false);
    }
  };

  if (!detail || !draft) {
    return (
      <div className="flex items-center justify-center h-full text-sm text-muted-foreground">
        Loading agent configuration...
      </div>
    );
  }

  const d = editing ? draft : detail;
  const selectedTools = new Set(d.tools);

  const toggleTool = (tool: string) => {
    const next = new Set(selectedTools);
    if (next.has(tool)) next.delete(tool);
    else next.add(tool);
    updateDraft({ tools: Array.from(next) });
  };

  return (
    <div className="space-y-5 overflow-y-auto h-full pr-1">
      {/* Action bar */}
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-semibold">Agent Configuration</h3>
        <div className="flex gap-1.5">
          {editing ? (
            <>
              <Button
                size="sm"
                variant="ghost"
                onClick={cancelEditing}
                disabled={saving}
                className="h-7 px-2.5 text-xs"
              >
                <X className="h-3.5 w-3.5 mr-1" />
                Cancel
              </Button>
              <Button
                size="sm"
                onClick={saveChanges}
                disabled={saving}
                className="h-7 px-2.5 text-xs"
              >
                <Save className="h-3.5 w-3.5 mr-1" />
                {saving ? "Saving..." : "Save"}
              </Button>
            </>
          ) : (
            <Button
              size="sm"
              variant="outline"
              onClick={startEditing}
              className="h-7 px-2.5 text-xs"
            >
              <Pencil className="h-3.5 w-3.5 mr-1" />
              Edit
            </Button>
          )}
        </div>
      </div>

      {/* --- Overview cards (read-only) --- */}
      <section>
        <div className="flex items-center gap-1.5 mb-3">
          <Cpu className="h-3.5 w-3.5 text-muted-foreground" />
          <h4 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
            Overview
          </h4>
        </div>
        <div className="grid grid-cols-2 gap-3">
          <ConfigCard
            label="Agent ID"
            value={
              <span className="font-mono text-xs">{d.agent_id}</span>
            }
            desc="Unique identifier (immutable)"
          />
          <ConfigCard
            label="Schema Version"
            value={d.schema_version}
            desc="Configuration schema version"
          />
          <ConfigCard
            label="Max Steps"
            value={
              editing ? (
                <Input
                  type="number"
                  min={1}
                  max={100}
                  value={d.max_steps}
                  onChange={(e) =>
                    updateDraft({
                      max_steps: parseInt(e.target.value) || 25,
                    })
                  }
                  className="h-7 w-20 text-sm"
                />
              ) : (
                d.max_steps
              )
            }
            desc="Maximum ReAct loop iterations per turn"
          />
          <ConfigCard
            label="Tools"
            value={
              <span className="flex items-center gap-1.5">
                <Wrench className="h-3.5 w-3.5" />
                {d.tools.length} tools
              </span>
            }
            desc={
              d.tools.length > 0
                ? d.tools.join(", ")
                : "No tools configured"
            }
          />
        </div>
      </section>

      {/* --- Model --- */}
      <section>
        <div className="flex items-center gap-1.5 mb-3">
          <Cpu className="h-3.5 w-3.5 text-muted-foreground" />
          <h4 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
            Model
          </h4>
        </div>
        {editing ? (
          <div>
            <FieldLabel>Model</FieldLabel>
            <Input
              value={d.model}
              onChange={(e) => updateDraft({ model: e.target.value })}
              placeholder="anthropic/claude-opus-4-6"
            />
            <Hint>
              Format: provider/model_id (anthropic, openai, google, ollama)
            </Hint>
          </div>
        ) : (
          <div className="rounded-lg border border-border bg-card p-3">
            <Badge variant="secondary" className="text-xs">
              {d.model}
            </Badge>
          </div>
        )}
      </section>

      {/* --- Display Name --- */}
      <section>
        <div className="flex items-center gap-1.5 mb-3">
          <Settings2 className="h-3.5 w-3.5 text-muted-foreground" />
          <h4 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
            Display Name
          </h4>
        </div>
        {editing ? (
          <div>
            <Input
              value={d.name}
              onChange={(e) => updateDraft({ name: e.target.value })}
              placeholder="My Agent"
            />
          </div>
        ) : (
          <div className="rounded-lg border border-border bg-card p-3">
            <p className="text-sm font-medium">{d.name || d.agent_id}</p>
          </div>
        )}
      </section>

      {/* --- System Prompt --- */}
      <section>
        <h4 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider mb-3">
          System Prompt
        </h4>
        {editing ? (
          <Textarea
            value={d.system_prompt}
            onChange={(e) =>
              updateDraft({ system_prompt: e.target.value })
            }
            placeholder="You are a helpful assistant."
            className="h-32 text-sm resize-none"
          />
        ) : (
          <div className="rounded-lg border border-border bg-card p-3">
            <p className="text-sm whitespace-pre-wrap leading-relaxed">
              {d.system_prompt || (
                <span className="text-muted-foreground italic">
                  No system prompt configured
                </span>
              )}
            </p>
          </div>
        )}
      </section>

      {/* --- Tools (edit mode) --- */}
      {editing && (
        <section>
          <div className="flex items-center gap-1.5 mb-3">
            <Wrench className="h-3.5 w-3.5 text-muted-foreground" />
            <h4 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
              Tools
            </h4>
          </div>
          <ToolMultiSelect
            available={availableTools}
            selected={selectedTools}
            onToggle={toggleTool}
          />
          <Hint>Select the tools this agent is allowed to use</Hint>
        </section>
      )}

      {/* --- Memory --- */}
      <section>
        <div className="flex items-center gap-1.5 mb-3">
          <Brain className="h-3.5 w-3.5 text-muted-foreground" />
          <h4 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
            Memory
          </h4>
        </div>
        {editing ? (
          <div className="space-y-3">
            <div>
              <FieldLabel>Strategy</FieldLabel>
              <ButtonGroup
                options={MEMORY_OPTIONS}
                value={d.memory.strategy as "none" | "session_only" | "persistent"}
                onChange={(v) => updateMemory({ strategy: v })}
              />
              <Hint>{MEMORY_HINTS[d.memory.strategy]}</Hint>
            </div>
            {d.memory.strategy === "persistent" && (
              <div>
                <FieldLabel>Vector Store</FieldLabel>
                <ButtonGroup
                  options={VECTOR_OPTIONS}
                  value={d.memory.vector_store as "chroma" | "qdrant"}
                  onChange={(v) => updateMemory({ vector_store: v })}
                />
              </div>
            )}
          </div>
        ) : (
          <div className="grid grid-cols-2 gap-3">
            <ConfigCard
              label="Strategy"
              value={
                <Badge
                  variant={
                    d.memory.strategy === "persistent"
                      ? "default"
                      : "secondary"
                  }
                  className="text-xs"
                >
                  {d.memory.strategy}
                </Badge>
              }
              desc={MEMORY_HINTS[d.memory.strategy]}
            />
            {d.memory.strategy === "persistent" && (
              <ConfigCard
                label="Vector Store"
                value={d.memory.vector_store}
                desc="Backend for storing long-term memories"
              />
            )}
          </div>
        )}
      </section>

      {/* --- Advanced --- */}
      <Collapsible open={advancedOpen} onOpenChange={setAdvancedOpen}>
        <CollapsibleTrigger className="flex items-center gap-1.5 text-xs font-semibold text-muted-foreground uppercase tracking-wider hover:text-foreground transition-colors">
          {advancedOpen ? (
            <ChevronDown className="h-3.5 w-3.5" />
          ) : (
            <ChevronRight className="h-3.5 w-3.5" />
          )}
          Advanced
        </CollapsibleTrigger>
        <CollapsibleContent>
          <div className="space-y-3 mt-3">
            {editing ? (
              <>
                <div>
                  <FieldLabel>Base URL</FieldLabel>
                  <Input
                    value={d.base_url ?? ""}
                    onChange={(e) =>
                      updateDraft({
                        base_url: e.target.value || null,
                      })
                    }
                    placeholder="https://api.example.com"
                  />
                  <Hint>
                    Custom API endpoint for proxies or self-hosted instances
                  </Hint>
                </div>
                <div>
                  <FieldLabel>API Key Env Variable</FieldLabel>
                  <Input
                    value={d.api_key_env ?? ""}
                    onChange={(e) =>
                      updateDraft({
                        api_key_env: e.target.value || null,
                      })
                    }
                    placeholder="MY_API_KEY"
                  />
                </div>
                <div>
                  <FieldLabel>Custom Headers</FieldLabel>
                  <Textarea
                    value={
                      d.headers
                        ? JSON.stringify(d.headers, null, 2)
                        : ""
                    }
                    onChange={(e) => {
                      try {
                        const parsed = e.target.value
                          ? JSON.parse(e.target.value)
                          : null;
                        updateDraft({ headers: parsed });
                      } catch {
                        // Allow invalid JSON while typing
                      }
                    }}
                    placeholder='{"x-app": "cli"}'
                    className="h-16 font-mono text-xs resize-none"
                  />
                </div>
                {d.memory.strategy === "persistent" && (
                  <>
                    <div>
                      <FieldLabel>Extraction Model</FieldLabel>
                      <Input
                        value={d.memory.extraction_model ?? ""}
                        onChange={(e) =>
                          updateMemory({
                            extraction_model: e.target.value || null,
                          })
                        }
                        placeholder="anthropic/claude-haiku-4-5-20251001"
                      />
                    </div>
                    <div>
                      <FieldLabel>Embedder Model</FieldLabel>
                      <Input
                        value={d.memory.embedder ?? ""}
                        onChange={(e) =>
                          updateMemory({
                            embedder: e.target.value || null,
                          })
                        }
                        placeholder="openai/text-embedding-3-small"
                      />
                    </div>
                  </>
                )}
              </>
            ) : (
              <div className="grid grid-cols-2 gap-3">
                {d.base_url && (
                  <ConfigCard label="Base URL" value={d.base_url} />
                )}
                {d.api_key_env && (
                  <ConfigCard
                    label="API Key Env"
                    value={
                      <span className="font-mono text-xs">
                        {d.api_key_env}
                      </span>
                    }
                  />
                )}
                {d.headers && Object.keys(d.headers).length > 0 && (
                  <ConfigCard
                    label="Custom Headers"
                    value={
                      <pre className="font-mono text-xs whitespace-pre-wrap">
                        {JSON.stringify(d.headers, null, 2)}
                      </pre>
                    }
                  />
                )}
                {d.memory.strategy === "persistent" && (
                  <>
                    {d.memory.extraction_model && (
                      <ConfigCard
                        label="Extraction Model"
                        value={d.memory.extraction_model}
                      />
                    )}
                    {d.memory.embedder && (
                      <ConfigCard
                        label="Embedder"
                        value={d.memory.embedder}
                      />
                    )}
                  </>
                )}
                {!d.base_url &&
                  !d.api_key_env &&
                  (!d.headers || Object.keys(d.headers).length === 0) &&
                  !(
                    d.memory.strategy === "persistent" &&
                    (d.memory.extraction_model || d.memory.embedder)
                  ) && (
                    <p className="text-xs text-muted-foreground col-span-2">
                      No advanced settings configured.
                    </p>
                  )}
              </div>
            )}
          </div>
        </CollapsibleContent>
      </Collapsible>
    </div>
  );
}
