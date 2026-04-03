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
import type { AgentSummary } from "@/App";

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
  const [yaml, setYaml] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleRegister = async () => {
    setLoading(true);
    setError(null);
    try {
      const resp = await fetch("/agents/", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ yaml_content: yaml }),
      });
      if (resp.status === 201) {
        const agent: AgentSummary = await resp.json();
        onCreated(agent);
        setYaml("");
      } else if (resp.status === 409) {
        setError("An agent with this name is already registered.");
      } else if (resp.status === 422) {
        const body = await resp.json();
        setError(
          body?.error?.message
            ? `Invalid YAML configuration. Check the error below.\n${body.error.message}`
            : "Invalid YAML configuration. Check the error below."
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

  return (
    <Dialog
      open={open}
      onOpenChange={(o) => {
        if (!o) {
          setYaml("");
          setError(null);
        }
        onOpenChange(o);
      }}
    >
      <DialogContent className="max-w-[640px]">
        <DialogHeader>
          <DialogTitle>Register New Agent</DialogTitle>
        </DialogHeader>

        <Textarea
          placeholder="Paste your agent YAML configuration here..."
          value={yaml}
          onChange={(e) => setYaml(e.target.value)}
          className="font-mono text-sm h-80 resize-none"
        />

        {error && (
          <p className="text-destructive text-sm whitespace-pre-wrap">{error}</p>
        )}

        <DialogFooter>
          <Button
            variant="ghost"
            onClick={() => {
              setYaml("");
              setError(null);
              onOpenChange(false);
            }}
            disabled={loading}
          >
            Discard
          </Button>
          <Button onClick={handleRegister} disabled={loading || !yaml.trim()}>
            {loading ? "Registering..." : "Register Agent"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
