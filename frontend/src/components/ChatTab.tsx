// src/components/ChatTab.tsx
import { useState, useRef, useEffect, createContext, useContext } from "react";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ScrollArea } from "@/components/ui/scroll-area";
import {
  ChevronRight,
  ChevronDown,
  Send,
  Loader2,
  User,
  Bot,
  RotateCcw,
  Wrench,
  Sparkles,
  FileText,
  Code,
} from "lucide-react";
import { cn } from "@/lib/utils";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { StepLog, ChatEntry, UseSSEChatReturn } from "@/hooks/useSSEChat";
import type { AgentSummary } from "@/App";

const MarkdownContext = createContext(false);

function MarkdownContent({ content }: { content: string }) {
  const markdown = useContext(MarkdownContext);
  if (!markdown) {
    return <p className="text-sm leading-relaxed whitespace-pre-wrap">{content}</p>;
  }
  return (
    <div className="prose prose-sm dark:prose-invert max-w-none prose-neutral [&_p]:my-1 [&_ul]:my-1 [&_ol]:my-1 [&_pre]:my-1.5 [&_pre]:bg-muted/50 [&_pre]:rounded-md [&_pre]:p-2.5 [&_pre]:text-foreground [&_code]:text-foreground [&_code]:bg-muted/50 [&_code]:rounded [&_code]:px-1 [&_code]:py-0.5 [&_code]:before:content-none [&_code]:after:content-none [&_code]:font-mono [&_code]:text-xs [&_th]:border-border [&_td]:border-border [&_hr]:border-border [&_thead]:border-border [&_h1]:text-foreground [&_h2]:text-foreground [&_h3]:text-foreground [&_h4]:text-foreground [&_strong]:text-foreground [&_a]:text-primary">
      <ReactMarkdown remarkPlugins={[remarkGfm]}>{content}</ReactMarkdown>
    </div>
  );
}

interface ChatTabProps {
  agent: AgentSummary;
  chatState: UseSSEChatReturn;
}

function StepCard({ stepLog }: { stepLog: StepLog }) {
  const isFinalAnswer = stepLog.tool_name === null;
  const [isOpen, setIsOpen] = useState(isFinalAnswer);
  const label = isFinalAnswer ? "Final Answer" : (stepLog.tool_name ?? "Step");

  return (
    <Collapsible open={isOpen} onOpenChange={setIsOpen}>
      <div
        className={cn(
          "rounded-lg border border-border bg-card",
          isFinalAnswer && "border-l-2 border-l-primary"
        )}
      >
        <CollapsibleTrigger className="flex items-center gap-2 w-full px-3 py-2.5 text-left hover:bg-accent/30 transition-colors rounded-t-lg">
          {isFinalAnswer ? (
            <Sparkles className="h-3.5 w-3.5 text-primary shrink-0" />
          ) : (
            <Wrench className="h-3.5 w-3.5 text-muted-foreground shrink-0" />
          )}
          <span className="text-xs text-muted-foreground font-mono shrink-0">
            #{stepLog.step}
          </span>
          <span className={cn(
            "text-sm font-medium flex-1 truncate",
            isFinalAnswer && "text-primary"
          )}>
            {label}
          </span>
          {stepLog.duration_ms > 0 && (
            <span className="text-xs text-muted-foreground shrink-0">
              {(stepLog.duration_ms / 1000).toFixed(1)}s
            </span>
          )}
          {isOpen ? (
            <ChevronDown className="h-3.5 w-3.5 text-muted-foreground shrink-0" />
          ) : (
            <ChevronRight className="h-3.5 w-3.5 text-muted-foreground shrink-0" />
          )}
        </CollapsibleTrigger>
        <CollapsibleContent>
          <div className="px-3 py-3 space-y-2 border-t border-border">
            {stepLog.reasoning && (
              <MarkdownContent content={stepLog.reasoning} />
            )}
            {stepLog.tool_input && (
              <pre className="text-xs font-mono bg-muted/50 rounded-md p-2.5 overflow-x-auto">
                {JSON.stringify(stepLog.tool_input, null, 2)}
              </pre>
            )}
            {stepLog.observation && (
              <div className="text-xs text-muted-foreground bg-muted/30 rounded-md p-2.5">
                <span className="font-semibold">Observation:</span>{" "}
                <MarkdownContent content={stepLog.observation} />
              </div>
            )}
          </div>
        </CollapsibleContent>
      </div>
    </Collapsible>
  );
}

function UserMessage({ message }: { message: string }) {
  return (
    <div className="flex justify-end gap-2">
      <div className="max-w-[80%] rounded-2xl rounded-tr-sm bg-primary text-primary-foreground px-4 py-2.5">
        <p className="text-sm leading-relaxed whitespace-pre-wrap">{message}</p>
      </div>
      <div className="shrink-0 w-7 h-7 rounded-full bg-primary/10 flex items-center justify-center mt-0.5">
        <User className="h-3.5 w-3.5 text-primary" />
      </div>
    </div>
  );
}

function AgentStepGroup({ entries }: { entries: ChatEntry[] }) {
  const steps = entries
    .filter((e): e is Extract<ChatEntry, { type: "step" }> => e.type === "step")
    .map((e) => e.stepLog);

  if (steps.length === 0) return null;

  return (
    <div className="flex gap-2">
      <div className="shrink-0 w-7 h-7 rounded-full bg-secondary flex items-center justify-center mt-0.5">
        <Bot className="h-3.5 w-3.5 text-secondary-foreground" />
      </div>
      <div className="flex-1 min-w-0 max-w-[85%] space-y-2">
        {steps.map((step, i) => (
          <StepCard key={i} stepLog={step} />
        ))}
      </div>
    </div>
  );
}

function ThinkingIndicator() {
  return (
    <div className="flex gap-2">
      <div className="shrink-0 w-7 h-7 rounded-full bg-secondary flex items-center justify-center">
        <Bot className="h-3.5 w-3.5 text-secondary-foreground" />
      </div>
      <div className="rounded-lg border border-border bg-card px-4 py-3 flex items-center gap-2">
        <Loader2 className="h-3.5 w-3.5 text-muted-foreground animate-spin" />
        <span className="text-sm text-muted-foreground">Thinking...</span>
      </div>
    </div>
  );
}

/**
 * Group entries into conversation turns: [user message, ...agent steps]
 */
function groupEntries(entries: ChatEntry[]): ChatEntry[][] {
  const groups: ChatEntry[][] = [];
  let current: ChatEntry[] = [];

  for (const entry of entries) {
    if (entry.type === "user") {
      if (current.length > 0) groups.push(current);
      current = [entry];
    } else {
      current.push(entry);
    }
  }
  if (current.length > 0) groups.push(current);
  return groups;
}

export default function ChatTab({ agent, chatState }: ChatTabProps) {
  const { entries, isStreaming, sessionId, error, sendMessage, clearSession } =
    chatState;
  const [inputValue, setInputValue] = useState("");
  const [markdownEnabled, setMarkdownEnabled] = useState(true);
  const bottomRef = useRef<HTMLDivElement>(null);

  // Auto-scroll to newest entry
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [entries.length]);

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

  const groups = groupEntries(entries);

  return (
    <MarkdownContext.Provider value={markdownEnabled}>
    <div className="flex flex-col h-full min-h-0 overflow-hidden">
      {/* Message scroll area */}
      <ScrollArea className="flex-1 min-h-0 pr-2">
        <div className="space-y-4 pb-2">
          {entries.length === 0 && !isStreaming && (
            <div className="flex flex-col items-center justify-center py-16 text-center">
              <div className="w-12 h-12 rounded-full bg-muted flex items-center justify-center mb-3">
                <Bot className="h-6 w-6 text-muted-foreground" />
              </div>
              <p className="text-sm text-muted-foreground">
                Send a message to start the conversation.
              </p>
            </div>
          )}

          {groups.map((group, gi) => (
            <div key={gi} className="space-y-3">
              {group[0]?.type === "user" && (
                <UserMessage message={group[0].message} />
              )}
              {group.filter((e) => e.type === "step").length > 0 && (
                <AgentStepGroup entries={group} />
              )}
            </div>
          ))}

          {isStreaming && (entries.length === 0 || entries[entries.length - 1]?.type === "user") && (
            <ThinkingIndicator />
          )}

          <div ref={bottomRef} />
        </div>
      </ScrollArea>

      {/* Error display */}
      {error && (
        <div className="rounded-md bg-destructive/10 border border-destructive/20 px-3 py-2 mb-2 shrink-0">
          <p className="text-destructive text-xs">{error}</p>
        </div>
      )}

      {/* Controls row */}
      <div className="flex justify-between items-center mb-2 shrink-0">
        <span className="text-xs text-muted-foreground">
          {sessionId ? `Session: ${sessionId.slice(0, 8)}...` : "New conversation"}
        </span>
        <div className="flex items-center gap-1">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => setMarkdownEnabled((v) => !v)}
            className="text-xs h-7 gap-1"
            title={markdownEnabled ? "Switch to plain text" : "Switch to Markdown"}
          >
            {markdownEnabled ? <Code className="h-3 w-3" /> : <FileText className="h-3 w-3" />}
            {markdownEnabled ? "Plain" : "Markdown"}
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={clearSession}
            className="text-xs h-7 gap-1"
          >
            <RotateCcw className="h-3 w-3" />
            New Conversation
          </Button>
        </div>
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
          size="icon"
          className="shrink-0"
        >
          {isStreaming ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <Send className="h-4 w-4" />
          )}
        </Button>
      </div>
    </div>
    </MarkdownContext.Provider>
  );
}
