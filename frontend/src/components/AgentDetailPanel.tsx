// src/components/AgentDetailPanel.tsx
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import type { AgentSummary } from "@/App";
import ChatTab from "@/components/ChatTab";
import HistoryTab from "@/components/HistoryTab";
import MemoryTab from "@/components/MemoryTab";

interface AgentDetailPanelProps {
  agent: AgentSummary;
}

export default function AgentDetailPanel({ agent }: AgentDetailPanelProps) {
  return (
    <div className="flex flex-col h-full">
      {/* Panel header */}
      <div className="flex items-center gap-3 px-6 py-4 border-b border-border shrink-0">
        <h2 className="text-xl font-semibold truncate">{agent.name}</h2>
        <Badge variant="secondary" className="shrink-0">{agent.model}</Badge>
      </div>

      {/* Tabs */}
      <Tabs defaultValue="chat" className="flex flex-col flex-1 overflow-hidden px-6 py-4">
        <TabsList className="shrink-0 self-start">
          <TabsTrigger value="chat">Chat</TabsTrigger>
          <TabsTrigger value="history">History</TabsTrigger>
          <TabsTrigger value="memory">Memory</TabsTrigger>
        </TabsList>

        <TabsContent value="chat" className="flex-1 mt-4 overflow-hidden">
          <ChatTab agent={agent} />
        </TabsContent>

        <TabsContent value="history" className="flex-1 mt-4 overflow-hidden">
          <HistoryTab agent={agent} />
        </TabsContent>

        <TabsContent value="memory" className="flex-1 mt-4 overflow-hidden">
          <MemoryTab agent={agent} />
        </TabsContent>
      </Tabs>
    </div>
  );
}
