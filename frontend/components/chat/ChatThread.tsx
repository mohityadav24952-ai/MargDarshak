"use client";
import type { Citation as C } from "@/lib/api/types";
import { Citation } from "./Citation";

export type ChatMsg = { id: string | number; role: string; content: string; citations?: C[] };

export function ChatThread({ messages }: { messages: ChatMsg[] }) {
  if (!messages.length) return null;
  return (
    <ol aria-label="Conversation" aria-live="polite" className="grid gap-2">
      {messages.map((m) => (
        <li key={m.id} className={`max-w-[85%] rounded-[var(--radius-md)] p-2 text-sm ${m.role === "user" ? "justify-self-end bg-surface-2" : "border border-line bg-surface"}`}>
          <span className="sr-only">{m.role === "user" ? "You said:" : "MargDarshak said:"}</span>
          <p className="whitespace-pre-wrap">{m.content}</p>
          {m.citations && m.citations.length > 0 && (
            <ul className="mt-2 grid gap-1">{m.citations.map((c, i) => <Citation key={c.id} c={c} n={i + 1} />)}</ul>
          )}
        </li>
      ))}
    </ol>
  );
}
