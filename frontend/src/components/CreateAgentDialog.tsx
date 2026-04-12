// src/components/CreateAgentDialog.tsx
import { useState } from "react";
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { FileText, Code } from "lucide-react";
import { cn } from "@/lib/utils";
import AgentFormFields, {
  DEFAULT_FORM_STATE,
  type AgentFormState,
} from "@/components/AgentFormFields";
import type { AgentSummary } from "@/App";

type InputMode = "form" | "yaml";

function formStateToYaml(s: AgentFormState): string {
  const lines: string[] = [];
  lines.push('schema_version: "1.0"');

  if (s.agent_id.trim()) lines.push(`agent_id: ${s.agent_id.trim()}`);
  if (s.name.trim()) lines.push(`name: ${s.name.trim()}`);
  lines.push(`model: ${s.model.trim()}`);

  if (s.system_prompt.trim()) {
    lines.push("system_prompt: |");
    for (const line of s.system_prompt.trim().split("\n")) {
      lines.push(`  ${line}`);
    }
  }

  const tools = s.tools
    .split(",")
    .map((t) => t.trim())
    .filter(Boolean);
  if (tools.length > 0) {
    lines.push("tools:");
    for (const t of tools) {
      lines.push(`  - ${t}`);
    }
  }

  if (s.max_steps !== 25) lines.push(`max_steps: ${s.max_steps}`);

  // Memory block
  const hasMemory =
    s.memory_strategy !== "session_only" ||
    (s.memory_strategy === "persistent" &&
      (s.vector_store !== "chroma" ||
        s.extraction_model.trim() ||
        s.embedder.trim()));
  if (hasMemory || s.memory_strategy !== "session_only") {
    lines.push("memory:");
    lines.push(`  strategy: ${s.memory_strategy}`);
    if (s.memory_strategy === "persistent") {
      if (s.vector_store !== "chroma") lines.push(`  vector_store: ${s.vector_store}`);
      if (s.extraction_model.trim()) lines.push(`  extraction_model: ${s.extraction_model.trim()}`);
      if (s.embedder.trim()) lines.push(`  embedder: ${s.embedder.trim()}`);
    }
  }

  if (s.base_url.trim()) lines.push(`base_url: ${s.base_url.trim()}`);
  if (s.api_key_env.trim()) lines.push(`api_key_env: ${s.api_key_env.trim()}`);

  if (s.headers.trim()) {
    try {
      const parsed = JSON.parse(s.headers.trim());
      if (typeof parsed === "object" && parsed !== null) {
        lines.push("headers:");
        for (const [k, v] of Object.entries(parsed)) {
          lines.push(`  ${k}: "${v}"`);
        }
      }
    } catch {
      // Invalid JSON — skip headers
    }
  }

  return lines.join("\n") + "\n";
}

interface CreateAgentDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onCreated: (agent: AgentSummary) => void;
}

export default function CreateAgentDialog({
  open,
  onOpenChange,
  onCreated,
}: CreateAgentDialogProps) {
  const [mode, setMode] = useState<InputMode>("form");
  const [formState, setFormState] = useState<AgentFormState>({ ...DEFAULT_FORM_STATE });
  const [yaml, setYaml] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const updateForm = (updates: Partial<AgentFormState>) => {
    setFormState((prev) => ({ ...prev, ...updates }));
  };

  const switchMode = (target: InputMode) => {
    if (target === mode) return;
    if (target === "yaml") {
      setYaml(formStateToYaml(formState));
    }
    setMode(target);
  };

  const getYamlContent = (): string => {
    return mode === "form" ? formStateToYaml(formState) : yaml;
  };

  const canSubmit = (): boolean => {
    if (mode === "form") return !!formState.model.trim();
    return !!yaml.trim();
  };

  const handleRegister = async () => {
    setLoading(true);
    setError(null);
    try {
      const resp = await fetch("/agents/", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ yaml_content: getYamlContent() }),
      });
      if (resp.status === 201) {
        const agent: AgentSummary = await resp.json();
        onCreated(agent);
        resetForm();
      } else if (resp.status === 409) {
        setError("An agent with this name is already registered.");
      } else if (resp.status === 422) {
        const body = await resp.json();
        setError(
          body?.error?.message
            ? `Invalid configuration:\n${body.error.message}`
            : "Invalid configuration. Please check your input."
        );
      } else {
        const body = await resp.json().catch(() => null);
        setError(body?.error?.message ?? "Failed to register agent.");
      }
    } catch {
      setError("Network error. Is the server running?");
    } finally {
      setLoading(false);
    }
  };

  const resetForm = () => {
    setFormState({ ...DEFAULT_FORM_STATE });
    setYaml("");
    setError(null);
    setMode("form");
  };

  return (
    <Dialog
      open={open}
      onOpenChange={(o) => {
        if (!o) resetForm();
        onOpenChange(o);
      }}
    >
      <DialogContent className="max-w-[720px] max-h-[85vh] flex flex-col">
        <DialogHeader>
          <div className="flex items-center justify-between pr-8">
            <DialogTitle>Register New Agent</DialogTitle>
            <div className="flex gap-0.5 border border-border rounded-md p-0.5">
              <Button
                variant={mode === "form" ? "secondary" : "ghost"}
                size="sm"
                onClick={() => switchMode("form")}
                className={cn("h-7 text-xs gap-1", mode === "form" && "ring-1 ring-primary")}
              >
                <FileText className="h-3 w-3" />
                Form
              </Button>
              <Button
                variant={mode === "yaml" ? "secondary" : "ghost"}
                size="sm"
                onClick={() => switchMode("yaml")}
                className={cn("h-7 text-xs gap-1", mode === "yaml" && "ring-1 ring-primary")}
              >
                <Code className="h-3 w-3" />
                YAML
              </Button>
            </div>
          </div>
        </DialogHeader>

        <div className="flex-1 overflow-y-auto min-h-0 pr-1">
          {mode === "form" ? (
            <AgentFormFields state={formState} onChange={updateForm} />
          ) : (
            <Textarea
              placeholder="Paste your agent YAML configuration here..."
              value={yaml}
              onChange={(e) => setYaml(e.target.value)}
              className="font-mono text-sm h-80 resize-none"
            />
          )}
        </div>

        {error && (
          <p className="text-destructive text-sm whitespace-pre-wrap shrink-0">{error}</p>
        )}

        <DialogFooter className="shrink-0">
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
          <Button onClick={handleRegister} disabled={loading || !canSubmit()}>
            {loading ? "Registering..." : "Register Agent"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
