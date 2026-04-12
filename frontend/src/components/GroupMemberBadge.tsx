// src/components/GroupMemberBadge.tsx
import { Bot } from "lucide-react";
import { cn } from "@/lib/utils";

const AGENT_COLORS = [
  { bg: "bg-blue-500/20", text: "text-blue-400", ring: "ring-blue-500/30" },
  { bg: "bg-green-500/20", text: "text-green-400", ring: "ring-green-500/30" },
  { bg: "bg-purple-500/20", text: "text-purple-400", ring: "ring-purple-500/30" },
  { bg: "bg-orange-500/20", text: "text-orange-400", ring: "ring-orange-500/30" },
  { bg: "bg-pink-500/20", text: "text-pink-400", ring: "ring-pink-500/30" },
  { bg: "bg-cyan-500/20", text: "text-cyan-400", ring: "ring-cyan-500/30" },
  { bg: "bg-yellow-500/20", text: "text-yellow-400", ring: "ring-yellow-500/30" },
  { bg: "bg-red-500/20", text: "text-red-400", ring: "ring-red-500/30" },
] as const;

export function getAgentColor(agentId: string, allAgentIds: string[]) {
  const index = allAgentIds.indexOf(agentId);
  return AGENT_COLORS[index >= 0 ? index % AGENT_COLORS.length : 0];
}

export function AgentAvatar({
  agentId,
  allAgentIds,
  className,
}: {
  agentId: string;
  allAgentIds: string[];
  className?: string;
}) {
  const color = getAgentColor(agentId, allAgentIds);
  return (
    <div
      className={cn(
        "shrink-0 w-7 h-7 rounded-full flex items-center justify-center",
        color.bg,
        className
      )}
    >
      <Bot className={cn("h-3.5 w-3.5", color.text)} />
    </div>
  );
}
