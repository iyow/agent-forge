// src/components/ChatTab.tsx
import { useState, useRef, useEffect } from "react";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ScrollArea } from "@/components/ui/scroll-area";
import { ChevronRight, ChevronDown } from "lucide-react";
import { cn } from "@/lib/utils";
import { useSSEChat, type StepLog } from "@/hooks/useSSEChat";
import type { AgentSummary } from "@/App";

interface ChatTabProps {
  agent: AgentSummary;
}

function StepCard({ stepLog }: { stepLog: StepLog }) {
  const isFinalAnswer = stepLog.tool_name === null;
  const [isOpen, setIsOpen] = useState(isFinalAnswer);
  const label = isFinalAnswer ? "Final Answer" : (stepLog.tool_name ?? "Step");

  return (
    <Collapsible open={isOpen} onOpenChange={(open) => setIsOpen(open)}>
      <div
        className={cn(
          "rounded-md border border-border",
          isFinalAnswer && "border-l-2 border-l-primary"
        )}
      >
        <CollapsibleTrigger className="flex items-center gap-2 w-full px-3 py-2 text-left hover:bg-accent/30 transition-colors rounded-t-md">
          <span className="text-xs text-muted-foreground font-mono shrink-0">
            #{stepLog.step}
          </span>
          <span className="text-sm font-semibold flex-1 truncate">{label}</span>
          {isOpen ? (
            <ChevronDown className="h-3.5 w-3.5 text-muted-foreground shrink-0" />
          ) : (
            <ChevronRight className="h-3.5 w-3.5 text-muted-foreground shrink-0" />
          )}
        </CollapsibleTrigger>
        <CollapsibleContent>
          <div className="px-3 py-3 space-y-2 border-t border-border">
            {stepLog.reasoning && (
              <p className="text-sm leading-relaxed whitespace-pre-wrap">
                {stepLog.reasoning}
              </p>
            )}
            {stepLog.tool_input && (
              <pre className="text-xs font-mono bg-muted/50 rounded p-2 overflow-x-auto">
                {JSON.stringify(stepLog.tool_input, null, 2)}
              </pre>
            )}
            {stepLog.observation && (
              <p className="text-xs text-muted-foreground">
                <span className="font-semibold">Observation:</span>{" "}
                {stepLog.observation}
              </p>
            )}
          </div>
        </CollapsibleContent>
      </div>
    </Collapsible>
  );
}

export default function ChatTab({ agent }: ChatTabProps) {
  const { steps, isStreaming, sessionId, error, sendMessage, clearSession } =
    useSSEChat();
  const [inputValue, setInputValue] = useState("");
  const bottomRef = useRef<HTMLDivElement>(null);

  // Auto-scroll to newest step
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [steps.length]);

  const handleSend = async () => {
    const message = inputValue.trim();
    if (!message || isStreaming) return;
    setInputValue("");
    await sendMessage(agent.agent_id, message);
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <div className="flex flex-col h-full">
      {/* Step cards scroll area */}
      <ScrollArea className="flex-1 pr-2">
        <div className="space-y-2 pb-2">
          {steps.length === 0 && !isStreaming && (
            <p className="text-sm text-muted-foreground text-center py-8">
              No messages yet. Send a message to start the conversation.
            </p>
          )}
          {isStreaming && steps.length === 0 && (
            <div className="rounded-md border border-border px-3 py-2">
              <span className="text-sm text-muted-foreground">Thinking...</span>
            </div>
          )}
          {steps.map((step, i) => (
            <StepCard key={i} stepLog={step} />
          ))}
          <div ref={bottomRef} />
        </div>
      </ScrollArea>

      {/* Error display */}
      {error && (
        <p className="text-destructive text-xs px-1 pb-1">{error}</p>
      )}

      {/* Controls row above input */}
      <div className="flex justify-between items-center mb-2 shrink-0">
        <span className="text-xs text-muted-foreground">
          {sessionId ? `Session: ${sessionId.slice(0, 8)}...` : "New conversation"}
        </span>
        <Button
          variant="ghost"
          size="sm"
          onClick={clearSession}
          className="text-xs h-7"
        >
          New Conversation
        </Button>
      </div>

      {/* Input area */}
      <div className="flex gap-2 shrink-0">
        <Input
          value={inputValue}
          onChange={(e) => setInputValue(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Type a message..."
          disabled={isStreaming}
          className="flex-1"
        />
        <Button
          onClick={handleSend}
          disabled={isStreaming || !inputValue.trim()}
          aria-label="Send message"
        >
          {isStreaming ? "Thinking..." : "Send"}
        </Button>
      </div>
    </div>
  );
}
