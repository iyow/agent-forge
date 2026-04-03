// src/App.tsx
import { useState } from "react";
import Sidebar from "@/components/Sidebar";
import AgentDetailPanel from "@/components/AgentDetailPanel";

export interface AgentSummary {
  agent_id: string;
  name: string;
  model: string;
  tool_count: number;
  memory_strategy: string;
}

export default function App() {
  const [selectedAgent, setSelectedAgent] = useState<AgentSummary | null>(null);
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
          selectedAgentId={selectedAgent?.agent_id ?? null}
          onSelect={setSelectedAgent}
          onAgentsChanged={handleRefresh}
          refreshKey={refreshKey}
        />
        <main className="flex-1 min-w-0 overflow-hidden">
          {selectedAgent ? (
            <AgentDetailPanel agent={selectedAgent} />
          ) : (
            <div className="flex items-center justify-center h-full text-muted-foreground text-sm">
              Select an agent from the sidebar to get started.
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
