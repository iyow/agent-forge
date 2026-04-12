// src/App.tsx
import { useState } from "react";
import Sidebar from "@/components/Sidebar";
import AgentDetailPanel from "@/components/AgentDetailPanel";
import GroupDetailPanel from "@/components/GroupDetailPanel";
import type { Selection } from "@/types/group";

export interface AgentSummary {
  agent_id: string;
  name: string;
  model: string;
  tool_count: number;
  memory_strategy: string;
}

export default function App() {
  const [selection, setSelection] = useState<Selection | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);

  const handleRefresh = () => setRefreshKey((k) => k + 1);

  return (
    <div className="flex flex-col h-screen bg-background text-foreground">
      {/* Header — 48px */}
      <header className="flex items-center px-6 h-12 border-b border-border shrink-0">
        <span className="text-sm font-semibold tracking-wide text-foreground">
          eeAgentForge
        </span>
      </header>

      {/* Main area */}
      <div className="flex flex-1 overflow-hidden">
        <Sidebar
          selection={selection}
          onSelect={setSelection}
          onDataChanged={handleRefresh}
          refreshKey={refreshKey}
        />
        <main className="flex-1 min-w-0 overflow-hidden">
          {selection?.kind === "agent" ? (
            <AgentDetailPanel key={selection.agent.agent_id} agent={selection.agent} />
          ) : selection?.kind === "group" ? (
            <GroupDetailPanel key={selection.group.group_id} group={selection.group} />
          ) : (
            <div className="flex flex-col items-center justify-center h-full text-muted-foreground gap-2">
              <p className="text-sm">Select an agent or group from the sidebar to get started.</p>
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
