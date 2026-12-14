"use client";
/** React side of the content engine (D-017): pick once per meaningful transition (context/destination change),
 * never on a timer or on every keystroke; remember what was shown (localStorage, across sessions) so lines
 * don't repeat; vary by a per-session seed. */
import { useEffect, useMemo, useRef, useState } from "react";
import quotesJson from "@content/travel_quotes.json";
import rahiiJson from "@content/mascot_dialogues/rahii.json";
import pandaJson from "@content/mascot_dialogues/panda.json";
import catJson from "@content/mascot_dialogues/explorer_cat.json";
import type { CompanionId } from "@/lib/store";
import { selectEntry, type ContentContext, type ContentEntry, type LanguagePref } from "./selector";

const QUOTES = quotesJson as ContentEntry[];
const DIALOGUES: Record<CompanionId, ContentEntry[]> = {
  rahii: rahiiJson as ContentEntry[],
  panda: pandaJson as ContentEntry[],
  meowchu: catJson as ContentEntry[],
};

const RECENT_KEY = "md.content.recent";
function readRecent(): string[] {
  try { return JSON.parse(localStorage.getItem(RECENT_KEY) ?? "[]") as string[]; } catch { return []; }
}
function remember(id: string) {
  try { localStorage.setItem(RECENT_KEY, JSON.stringify([id, ...readRecent().filter((x) => x !== id)].slice(0, 60))); } catch { /* private mode */ }
}
function sessionSeed(): number {
  try {
    const v = sessionStorage.getItem("md.content.seed");
    if (v) return Number(v);
    const s = Math.floor(Math.random() * 10_000);
    sessionStorage.setItem("md.content.seed", String(s));
    return s;
  } catch { return Math.floor(Math.random() * 10_000); }
}

type Opts = { themes?: string[]; partySize?: number | null; language?: LanguagePref };

function usePick(pool: ContentEntry[] | null, context: ContentContext | null, o: Opts, key: string): ContentEntry | null {
  const [entry, setEntry] = useState<ContentEntry | null>(null);
  const n = useRef(0);
  useEffect(() => {
    if (!pool || !context) { setEntry(null); return; }
    n.current += 1;
    const e = selectEntry(pool, { context, themes: o.themes, partySize: o.partySize, language: o.language ?? "mixed", recent: readRecent(), seed: sessionSeed() + n.current });
    if (e) remember(e.id);
    setEntry(e);
    // Re-pick only when the meaningful key changes (context, destination, companion), not on every render.
  }, [key]); // eslint-disable-line react-hooks/exhaustive-deps
  return entry;
}

/** One travel quote for the screen; changes only when context or destination themes change. */
export function useTravelQuote(context: ContentContext, o: Opts = {}): ContentEntry | null {
  const key = `${context}|${(o.themes ?? []).join(",")}|${o.partySize ?? ""}`;
  return usePick(QUOTES, context, o, key);
}

/** A dialogue line from the chosen companion for a state transition; `null` context = stay quiet. */
export function useMascotDialogue(companion: CompanionId, context: ContentContext | null, o: Opts = {}, trigger = ""): ContentEntry | null {
  const pool = useMemo(() => DIALOGUES[companion], [companion]);
  const key = `${companion}|${context}|${trigger}|${(o.themes ?? []).join(",")}`;
  return usePick(pool, context, o, key);
}
