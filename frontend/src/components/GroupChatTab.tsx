// src/components/GroupChatTab.tsx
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
  Users,
  Wrench,
  FileText,
  Code,
} from "lucide-react";
import { cn } from "@/lib/utils";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { AgentAvatar, getAgentColor } from "@/components/GroupMemberBadge";
import type { GroupChatEntry, GroupDetail, ActiveAgentInfo } from "@/types/group";
import type { UseGroupSSEChatReturn } from "@/hooks/useGroupSSEChat";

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

// --- Types ---

interface AgentResponse {
  agentId: string;
  steps: Array<{ toolName: string; toolInput: Record<string, unknown> | null }>;
  answer?: string;
  error?: string;
}

interface RoundGroup {
  userMessage: string | null;
  agentResponses: AgentResponse[];
}

/** Find the last pending (no answer/error) entry for agentId, or create a new one. */
function findOrCreatePending(responses: AgentResponse[], agentId: string): AgentResponse {
  for (let i = responses.length - 1; i >= 0; i--) {
    const r = responses[i];
    if (r.agentId === agentId && !r.answer && !r.error) return r;
  }
  const entry: AgentResponse = { agentId, steps: [] };
  responses.push(entry);
  return entry;
}

function groupEntriesByRound(entries: GroupChatEntry[]): RoundGroup[] {
  const rounds: RoundGroup[] = [];
  let current: RoundGroup | null = null;

  for (const entry of entries) {
    if (entry.type === "user") {
      if (current) rounds.push(current);
      current = { userMessage: entry.message, agentResponses: [] };
    } else if (entry.type === "agent_start") {
      if (!current) current = { userMessage: null, agentResponses: [] };
    } else if (entry.type === "agent_step") {
      if (!current) current = { userMessage: null, agentResponses: [] };
      const agent = findOrCreatePending(current.agentResponses, entry.agentId);
      agent.steps.push({ toolName: entry.toolName, toolInput: entry.toolInput });
    } else if (entry.type === "agent_done") {
      if (!current) current = { userMessage: null, agentResponses: [] };
      const agent = findOrCreatePending(current.agentResponses, entry.agentId);
      agent.answer = entry.answer;
    } else if (entry.type === "agent_error") {
      if (!current) current = { userMessage: null, agentResponses: [] };
      const agent = findOrCreatePending(current.agentResponses, entry.agentId);
      agent.error = entry.error;
    } else if (entry.type === "round_done") {
      if (current) {
        rounds.push(current);
        current = null;
      }
    }
  }
  if (current) rounds.push(current);
  return rounds;
}

// --- Sub-components ---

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

function AgentResponseCard({
  agentId,
  data,
  allAgentIds,
  activeInfo,
}: {
  agentId: string;
  data: { steps: Array<{ toolName: string; toolInput: Record<string, unknown> | null }>; answer?: string; error?: string };
  allAgentIds: string[];
  activeInfo?: ActiveAgentInfo;
}) {
  const color = getAgentColor(agentId, allAgentIds);
  const isStillThinking = activeInfo != null && !data.answer && !data.error;
  // Auto-expand tool calls while agent is actively working
  const [stepsOpen, setStepsOpen] = useState(false);
  const effectiveStepsOpen = stepsOpen || isStillThinking;

  return (
    <div className="flex gap-2">
      <AgentAvatar agentId={agentId} allAgentIds={allAgentIds} className="mt-0.5" />
      <div className="flex-1 min-w-0 max-w-[85%]">
        <span className={cn("text-xs font-medium mb-1 block", color.text)}>{agentId}</span>

        {/* Prominent thinking/working card shown while agent is active */}
        {isStillThinking && (
          <div className="rounded-lg border border-border bg-muted/30 px-3 py-2.5 mb-1.5 flex items-center gap-2">
            <Loader2 className="h-3.5 w-3.5 text-muted-foreground animate-spin shrink-0" />
            {activeInfo.currentTool ? (
              <div className="flex items-center gap-1.5 min-w-0">
                <span className="text-xs text-muted-foreground shrink-0">using</span>
                <span className="text-xs font-mono bg-background/60 rounded px-1.5 py-0.5 text-foreground truncate">
                  {activeInfo.currentTool}
                </span>
                {activeInfo.stepCount > 1 && (
                  <span className="text-xs text-muted-foreground/60 shrink-0">
                    (step {activeInfo.stepCount})
                  </span>
                )}
              </div>
            ) : (
              <span className="text-xs text-muted-foreground">thinking...</span>
            )}
          </div>
        )}

        {data.steps.length > 0 && (
          <Collapsible open={effectiveStepsOpen} onOpenChange={setStepsOpen}>
            <CollapsibleTrigger className="flex items-center gap-1.5 text-xs text-muted-foreground hover:text-foreground transition-colors mb-1.5">
              <Wrench className="h-3 w-3" />
              {data.steps.length} tool {data.steps.length === 1 ? "call" : "calls"}
              {effectiveStepsOpen ? <ChevronDown className="h-3 w-3" /> : <ChevronRight className="h-3 w-3" />}
            </CollapsibleTrigger>
            <CollapsibleContent>
              <div className="space-y-1 mb-2">
                {data.steps.map((step, i) => (
                  <div key={i} className="rounded border border-border bg-card px-2.5 py-1.5">
                    <span className="text-xs font-mono text-muted-foreground">{step.toolName}</span>
                    {step.toolInput && (
                      <pre className="text-xs font-mono bg-muted/50 rounded p-1.5 mt-1 overflow-x-auto">
                        {JSON.stringify(step.toolInput, null, 2)}
                      </pre>
                    )}
                  </div>
                ))}
              </div>
            </CollapsibleContent>
          </Collapsible>
        )}

        {data.error && (
          <div className="rounded-lg border border-destructive/20 bg-destructive/10 px-3 py-2">
            <p className="text-xs text-destructive">{data.error}</p>
          </div>
        )}

        {data.answer && (
          <div className="rounded-lg border border-border bg-card px-3 py-2.5">
            <MarkdownContent content={data.answer} />
          </div>
        )}
      </div>
    </div>
  );
}

function ThinkingIndicator({
  agentId,
  info,
  allAgentIds,
}: {
  agentId: string;
  info: ActiveAgentInfo;
  allAgentIds: string[];
}) {
  const color = getAgentColor(agentId, allAgentIds);
  return (
    <div className="flex gap-2">
      <AgentAvatar agentId={agentId} allAgentIds={allAgentIds} />
      <div className="rounded-lg border border-border bg-card px-4 py-3 flex items-center gap-2">
        <Loader2 className="h-3.5 w-3.5 text-muted-foreground animate-spin" />
        <span className={cn("text-sm font-medium", color.text)}>{agentId}</span>
        {info.currentTool ? (
          <>
            <span className="text-sm text-muted-foreground">using</span>
            <span className="text-xs font-mono bg-muted/50 rounded px-1.5 py-0.5 text-muted-foreground">
              {info.currentTool}
            </span>
            {info.stepCount > 1 && (
              <span className="text-xs text-muted-foreground/60">
                step {info.stepCount}
              </span>
            )}
          </>
        ) : (
          <span className="text-sm text-muted-foreground">thinking...</span>
        )}
      </div>
    </div>
  );
}

// --- @mention picker ---

function MentionPicker({
  filter,
  members,
  allAgentIds,
  onSelect,
}: {
  filter: string;
  members: string[];
  allAgentIds: string[];
  onSelect: (agentId: string) => void;
}) {
  const showAll = "all".includes(filter.toLowerCase());
  const filtered = members.filter((m) =>
    m.toLowerCase().includes(filter.toLowerCase())
  );
  if (!showAll && filtered.length === 0) return null;

  return (
    <div className="absolute bottom-full left-0 mb-1 w-56 rounded-md border border-border bg-popover shadow-md z-10">
      {showAll && (
        <button
          onMouseDown={(e) => {
            e.preventDefault();
            onSelect("all");
          }}
          className="flex items-center gap-2 w-full px-3 py-1.5 text-sm hover:bg-accent transition-colors border-b border-border"
        >
          <div className="w-5 h-5 rounded-full bg-primary/15 flex items-center justify-center">
            <Users className="h-3 w-3 text-primary" />
          </div>
          <span className="font-medium">all</span>
          <span className="text-xs text-muted-foreground ml-auto">所有成员</span>
        </button>
      )}
      {filtered.map((agentId) => (
        <button
          key={agentId}
          onMouseDown={(e) => {
            e.preventDefault();
            onSelect(agentId);
          }}
          className="flex items-center gap-2 w-full px-3 py-1.5 text-sm hover:bg-accent transition-colors"
        >
          <AgentAvatar agentId={agentId} allAgentIds={allAgentIds} className="w-5 h-5" />
          <span>{agentId}</span>
        </button>
      ))}
    </div>
  );
}

// --- Main Component ---

interface GroupChatTabProps {
  group: GroupDetail;
  chatState: UseGroupSSEChatReturn;
}

export default function GroupChatTab({ group, chatState }: GroupChatTabProps) {
  const { entries, isStreaming, error, activeAgents, sendMessage } = chatState;
  const [inputValue, setInputValue] = useState("");
  const [markdownEnabled, setMarkdownEnabled] = useState(true);
  const [mention, setMention] = useState<{ startIndex: number; filter: string } | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const allAgentIds = group.members.map((m) => m.agent_id);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [entries.length, activeAgents.size]);

  const handleSend = async () => {
    const message = inputValue.trim();
    if (!message || isStreaming) return;
    setInputValue("");
    setMention(null);
    await sendMessage(group.group_id, message);
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
    if (e.key === "Escape" && mention) {
      setMention(null);
    }
  };

  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const value = e.target.value;
    setInputValue(value);

    const cursorPos = e.target.selectionStart ?? value.length;
    const textBeforeCursor = value.slice(0, cursorPos);
    const atMatch = textBeforeCursor.match(/@([a-zA-Z0-9_-]*)$/);

    if (atMatch) {
      setMention({ startIndex: atMatch.index!, filter: atMatch[1] });
    } else {
      setMention(null);
    }
  };

  const handleMentionSelect = (agentId: string) => {
    if (!mention) return;
    const before = inputValue.slice(0, mention.startIndex);
    const after = inputValue.slice(mention.startIndex + mention.filter.length + 1);
    setInputValue(`${before}@${agentId} ${after}`);
    setMention(null);
    inputRef.current?.focus();
  };

  const rounds = groupEntriesByRound(entries);

  // Collect agent IDs that already appear in the last (current) round
  const lastRound = rounds.length > 0 ? rounds[rounds.length - 1] : null;
  const agentsInCurrentRound = lastRound
    ? new Set(lastRound.agentResponses.map((r) => r.agentId))
    : new Set<string>();

  return (
    <MarkdownContext.Provider value={markdownEnabled}>
      <div className="flex flex-col h-full min-h-0 overflow-hidden">
        {/* Message scroll area */}
        <ScrollArea className="flex-1 min-h-0 pr-2">
          <div className="space-y-4 pb-2">
            {entries.length === 0 && !isStreaming && (
              <div className="flex flex-col items-center justify-center py-16 text-center">
                <div className="w-12 h-12 rounded-full bg-muted flex items-center justify-center mb-3">
                  <User className="h-6 w-6 text-muted-foreground" />
                </div>
                <p className="text-sm text-muted-foreground">
                  Send a message to start the group conversation.
                </p>
                <p className="text-xs text-muted-foreground mt-1">
                  Use @agent_id to mention specific agents, or @all to mention everyone.
                </p>
              </div>
            )}

            {rounds.map((round, ri) => (
              <div key={ri} className="space-y-3">
                {round.userMessage && <UserMessage message={round.userMessage} />}
                {round.agentResponses.map((resp, i) => {
                  // Only pass activeInfo to the last entry for this agent
                  const isLastForAgent = !round.agentResponses
                    .slice(i + 1)
                    .some((r) => r.agentId === resp.agentId);
                  return (
                    <AgentResponseCard
                      key={`${resp.agentId}-${i}`}
                      agentId={resp.agentId}
                      data={resp}
                      allAgentIds={allAgentIds}
                      activeInfo={isLastForAgent ? activeAgents.get(resp.agentId) : undefined}
                    />
                  );
                })}
              </div>
            ))}

            {/* Standalone thinking indicators only for agents not yet in the current round */}
            {Array.from(activeAgents.entries())
              .filter(([agentId]) => !agentsInCurrentRound.has(agentId))
              .map(([agentId, info]) => (
                <ThinkingIndicator key={agentId} agentId={agentId} info={info} allAgentIds={allAgentIds} />
              ))}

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
            {group.members.length} agents · {group.dispatch_mode}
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
          </div>
        </div>

        {/* Input area with @mention picker */}
        <div className="relative flex gap-2 shrink-0">
          {mention && (
            <MentionPicker
              filter={mention.filter}
              members={allAgentIds}
              allAgentIds={allAgentIds}
              onSelect={handleMentionSelect}
            />
          )}
          <Input
            ref={inputRef}
            value={inputValue}
            onChange={handleInputChange}
            onKeyDown={handleKeyDown}
            onBlur={() => setTimeout(() => setMention(null), 150)}
            placeholder="Type a message... (use @ to mention agents)"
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
