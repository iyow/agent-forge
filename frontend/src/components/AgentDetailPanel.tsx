// src/components/AgentDetailPanel.tsx
import { useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { MessageCircle, Clock, Brain, Settings2 } from "lucide-react";
import type { AgentSummary } from "@/App";
import { useSSEChat } from "@/hooks/useSSEChat";
import ChatTab from "@/components/ChatTab";
import HistoryTab from "@/components/HistoryTab";
import MemoryTab from "@/components/MemoryTab";
import AgentInfoTab from "@/components/AgentInfoTab";

interface AgentDetailPanelProps {
  agent: AgentSummary;
}

export default function AgentDetailPanel({ agent }: AgentDetailPanelProps) {
  const chatState = useSSEChat();
  const [activeTab, setActiveTab] = useState<string | number | null>("chat");

  const handleResumeSession = async (targetSessionId: string) => {
    await chatState.resumeSession(agent.agent_id, targetSessionId);
    setActiveTab("chat");
  };

  return (
    <div className="flex flex-col h-full">
      {/* Panel header */}
      <div className="flex items-center gap-3 px-6 py-4 border-b border-border shrink-0">
        <h2 className="text-xl font-semibold truncate">{agent.name}</h2>
        <Badge variant="secondary" className="shrink-0">{agent.model}</Badge>
      </div>

      {/* Tabs */}
      <Tabs value={activeTab} onValueChange={setActiveTab} className="flex flex-col flex-1 overflow-hidden px-6 py-4">
        <TabsList className="shrink-0 self-start">
          <TabsTrigger value="chat">
            <MessageCircle className="h-3.5 w-3.5" />
            Chat
          </TabsTrigger>
          <TabsTrigger value="history">
            <Clock className="h-3.5 w-3.5" />
            History
          </TabsTrigger>
          <TabsTrigger value="memory">
            <Brain className="h-3.5 w-3.5" />
            Memory
          </TabsTrigger>
          <TabsTrigger value="info">
            <Settings2 className="h-3.5 w-3.5" />
            Info
          </TabsTrigger>
        </TabsList>

        <TabsContent value="chat" className="flex-1 mt-4 overflow-hidden">
          <ChatTab agent={agent} chatState={chatState} />
        </TabsContent>

        <TabsContent value="history" className="flex-1 mt-4 overflow-hidden">
          <HistoryTab agent={agent} onResumeSession={handleResumeSession} />
        </TabsContent>

        <TabsContent value="memory" className="flex-1 mt-4 overflow-hidden">
          <MemoryTab agent={agent} />
        </TabsContent>

        <TabsContent value="info" className="flex-1 mt-4 overflow-hidden">
          <AgentInfoTab agent={agent} />
        </TabsContent>
      </Tabs>
    </div>
  );
}
