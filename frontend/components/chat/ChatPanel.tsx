"use client";
/** Conversational planning (§3.2). Degrades to "Rahii is resting; use the form" when no LLM is available;
 * the deterministic extractor still fills requirements, so typing a trip keeps working. */
import { Companion } from "@/components/companion/Companion";
import { useRahiiState } from "@/components/rahii/useRahiiState";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { useChatTurn } from "@/lib/api/hooks/chat";
import type { ChatTurnOut, Citation } from "@/lib/api/types";
import { ChatThread, type ChatMsg } from "./ChatThread";
import { ChatComposer } from "./ChatComposer";
import { RequirementSummary } from "./RequirementSummary";
import { ErrorState } from "@/components/ui/ErrorState";
import { useAppStore } from "@/lib/store";

export function ChatPanel() {
  const router = useRouter();
  const setLast = useAppStore((s) => s.setLastSearchId);
  const [searchId, setSearchId] = useState<string | null>(null);
  const [last, setLastTurn] = useState<ChatTurnOut | null>(null);
  const turn = useChatTurn();
  const msgs: ChatMsg[] = (last?.messages ?? []).map((m) => ({
    id: m.id as number,
    role: m.role as string,
    content: m.content as string,
    citations: ((m.meta as { citations?: Citation[] } | undefined)?.citations ?? []) as Citation[],
  }));
  const rahii = useRahiiState({ loading: turn.isPending, error: turn.isError, llmAvailable: last ? last.llm_available : undefined, needsInput: last?.state.status === "collecting" });
  return (
    <section aria-labelledby="chat-h" className="grid gap-3 rounded-[var(--radius-md)] border border-line bg-surface p-3">
      <div className="flex items-center gap-3">
        <Companion state={rahii} size={40} />
        <h2 id="chat-h" className="font-semibold">Or just tell us about your trip</h2>
      </div>
      <p className="text-sm text-ink-muted">English or Hinglish, e.g. “kal Dehradun se Bengaluru, 2 log, 8k ke andar”. Phone numbers, emails and names are removed before anything is processed.</p>
      {last && !last.llm_available && (
        <p role="status" className="text-sm">AI replies are resting: replies use simple templates. The form below always works.</p>
      )}
      <ChatThread messages={msgs} />
      {last && <RequirementSummary state={last.state} />}
      {turn.isError && <ErrorState error={turn.error} />}
      <ChatComposer
        busy={turn.isPending}
        placeholder="Where are you going, when, and how many people?"
        onSend={(text) =>
          turn.mutate(
            { searchId, text },
            {
              onSuccess: ({ searchId: id, turn: t }) => {
                setSearchId(id);
                setLast(id);
                setLastTurn(t);
                if (t.run_id) router.push(`/plan/${id}?run=${t.run_id}`);
              },
            },
          )
        }
      />
    </section>
  );
}
