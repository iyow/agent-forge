// src/components/AgentFormFields.tsx
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { Info, ChevronDown, ChevronRight } from "lucide-react";
import { cn } from "@/lib/utils";
import { useState, useEffect } from "react";

export interface AgentFormState {
  model: string;
  agent_id: string;
  name: string;
  system_prompt: string;
  tools: string;
  max_steps: number;
  memory_strategy: "none" | "session_only" | "persistent";
  vector_store: "chroma" | "qdrant";
  base_url: string;
  api_key_env: string;
  headers: string;
  extraction_model: string;
  embedder: string;
}

export const DEFAULT_FORM_STATE: AgentFormState = {
  model: "",
  agent_id: "",
  name: "",
  system_prompt: "",
  tools: "",
  max_steps: 25,
  memory_strategy: "session_only",
  vector_store: "chroma",
  base_url: "",
  api_key_env: "",
  headers: "",
  extraction_model: "",
  embedder: "",
};

function Hint({ children }: { children: React.ReactNode }) {
  return (
    <p className="flex items-start gap-1.5 mt-1 text-[11px] text-muted-foreground leading-relaxed">
      <Info className="size-3 shrink-0 mt-0.5" />
      <span>{children}</span>
    </p>
  );
}

function FieldLabel({ children, required }: { children: React.ReactNode; required?: boolean }) {
  return (
    <label className="text-sm font-medium mb-1.5 block">
      {children}
      {required && <span className="text-destructive ml-0.5">*</span>}
    </label>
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
          className={cn("flex-1 text-xs", value === opt.value && "ring-1 ring-primary")}
        >
          {opt.label}
        </Button>
      ))}
    </div>
  );
}

const MEMORY_OPTIONS = [
  { value: "none" as const, label: "None" },
  { value: "session_only" as const, label: "Session" },
  { value: "persistent" as const, label: "Persistent" },
];

const MEMORY_HINTS: Record<string, string> = {
  none: "No memory — each conversation starts fresh with no history",
  session_only: "In-memory only — history kept during the session, cleared on restart",
  persistent: "Long-term memory via vector store — facts extracted and recalled across sessions",
};

const VECTOR_OPTIONS = [
  { value: "chroma" as const, label: "ChromaDB" },
  { value: "qdrant" as const, label: "Qdrant" },
];

interface AgentFormFieldsProps {
  state: AgentFormState;
  onChange: (updates: Partial<AgentFormState>) => void;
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
        <ChevronDown className={cn("h-3.5 w-3.5 shrink-0 ml-2 transition-transform", open && "rotate-180")} />
      </button>

      {open && (
        <div className="absolute z-10 mt-1 w-full rounded-md border border-border bg-popover shadow-md max-h-40 overflow-y-auto">
          {available.length === 0 ? (
            <p className="text-xs text-muted-foreground p-3">No tools registered.</p>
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

export default function AgentFormFields({ state, onChange }: AgentFormFieldsProps) {
  const [advancedOpen, setAdvancedOpen] = useState(false);
  const [availableTools, setAvailableTools] = useState<string[]>([]);

  useEffect(() => {
    fetch("/agents/tools")
      .then((r) => r.json())
      .then((data) => setAvailableTools(Array.isArray(data) ? data : []))
      .catch(() => setAvailableTools([]));
  }, []);

  const selectedTools = new Set(
    state.tools.split(",").map((t) => t.trim()).filter(Boolean)
  );

  const toggleTool = (tool: string) => {
    const next = new Set(selectedTools);
    if (next.has(tool)) {
      next.delete(tool);
    } else {
      next.add(tool);
    }
    onChange({ tools: Array.from(next).join(", ") });
  };

  return (
    <div className="space-y-4">
      {/* --- Basic Info --- */}
      <section className="space-y-3">
        <h4 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">Basic Info</h4>

        <div>
          <FieldLabel required>Model</FieldLabel>
          <Input
            value={state.model}
            onChange={(e) => onChange({ model: e.target.value })}
            placeholder="anthropic/claude-opus-4-6"
          />
          <Hint>Format: provider/model_id. Providers: anthropic, openai, google, ollama</Hint>
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div>
            <FieldLabel>Agent ID</FieldLabel>
            <Input
              value={state.agent_id}
              onChange={(e) => onChange({ agent_id: e.target.value })}
              placeholder="my-agent"
            />
            <Hint>Unique identifier. Auto-generated if empty</Hint>
          </div>
          <div>
            <FieldLabel>Display Name</FieldLabel>
            <Input
              value={state.name}
              onChange={(e) => onChange({ name: e.target.value })}
              placeholder="My Agent"
            />
            <Hint>Defaults to Agent ID if empty</Hint>
          </div>
        </div>
      </section>

      {/* --- Behavior --- */}
      <section className="space-y-3">
        <h4 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">Behavior</h4>

        <div>
          <FieldLabel>System Prompt</FieldLabel>
          <Textarea
            value={state.system_prompt}
            onChange={(e) => onChange({ system_prompt: e.target.value })}
            placeholder="You are a helpful assistant."
            className="h-24 text-sm resize-none"
          />
          <Hint>Instructions that define the agent's personality and behavior</Hint>
        </div>

        <div>
          <FieldLabel>Max Steps</FieldLabel>
          <Input
            type="number"
            min={1}
            max={100}
            value={state.max_steps}
            onChange={(e) => onChange({ max_steps: parseInt(e.target.value) || 25 })}
            className="w-24"
          />
          <Hint>Maximum ReAct loop iterations per turn (default: 25)</Hint>
        </div>
      </section>

      {/* --- Tools --- */}
      <section className="space-y-3">
        <h4 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">Tools</h4>
        <div>
          <FieldLabel>Available Tools</FieldLabel>
          <ToolMultiSelect
            available={availableTools}
            selected={selectedTools}
            onToggle={toggleTool}
          />
          <Hint>Select the tools this agent is allowed to use</Hint>
        </div>
      </section>

      {/* --- Memory --- */}
      <section className="space-y-3">
        <h4 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">Memory</h4>
        <div>
          <FieldLabel>Strategy</FieldLabel>
          <ButtonGroup
            options={MEMORY_OPTIONS}
            value={state.memory_strategy}
            onChange={(v) => onChange({ memory_strategy: v })}
          />
          <Hint>{MEMORY_HINTS[state.memory_strategy]}</Hint>
        </div>

        {state.memory_strategy === "persistent" && (
          <div>
            <FieldLabel>Vector Store</FieldLabel>
            <ButtonGroup
              options={VECTOR_OPTIONS}
              value={state.vector_store}
              onChange={(v) => onChange({ vector_store: v })}
            />
            <Hint>Backend for storing and retrieving long-term memories</Hint>
          </div>
        )}
      </section>

      {/* --- Advanced --- */}
      <Collapsible open={advancedOpen} onOpenChange={setAdvancedOpen}>
        <CollapsibleTrigger className="flex items-center gap-1.5 text-xs font-semibold text-muted-foreground uppercase tracking-wider hover:text-foreground transition-colors">
          {advancedOpen ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}
          Advanced
        </CollapsibleTrigger>
        <CollapsibleContent>
          <div className="space-y-3 mt-3">
            <div>
              <FieldLabel>Base URL</FieldLabel>
              <Input
                value={state.base_url}
                onChange={(e) => onChange({ base_url: e.target.value })}
                placeholder="https://api.example.com"
              />
              <Hint>Custom API endpoint for proxies or self-hosted instances</Hint>
            </div>

            <div>
              <FieldLabel>API Key Env Variable</FieldLabel>
              <Input
                value={state.api_key_env}
                onChange={(e) => onChange({ api_key_env: e.target.value })}
                placeholder="MY_API_KEY"
              />
              <Hint>Name of the environment variable holding the API key</Hint>
            </div>

            <div>
              <FieldLabel>Custom Headers</FieldLabel>
              <Textarea
                value={state.headers}
                onChange={(e) => onChange({ headers: e.target.value })}
                placeholder='{"x-app": "cli", "anthropic-version": "2023-06-01"}'
                className="h-16 font-mono text-xs resize-none"
              />
              <Hint>JSON object of custom HTTP headers for API requests</Hint>
            </div>

            {state.memory_strategy === "persistent" && (
              <>
                <div>
                  <FieldLabel>Extraction Model</FieldLabel>
                  <Input
                    value={state.extraction_model}
                    onChange={(e) => onChange({ extraction_model: e.target.value })}
                    placeholder="anthropic/claude-haiku-4-5-20251001"
                  />
                  <Hint>Model used to extract facts from conversation for memory</Hint>
                </div>
                <div>
                  <FieldLabel>Embedder Model</FieldLabel>
                  <Input
                    value={state.embedder}
                    onChange={(e) => onChange({ embedder: e.target.value })}
                    placeholder="openai/text-embedding-3-small"
                  />
                  <Hint>Model used to generate vector embeddings for memory storage</Hint>
                </div>
              </>
            )}
          </div>
        </CollapsibleContent>
      </Collapsible>
    </div>
  );
}
