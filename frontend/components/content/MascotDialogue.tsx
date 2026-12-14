"use client";
/** The chosen companion plus one short line for a meaningful state change (D-017). Speaks only when the context
 * (or `trigger`) changes, stays a few seconds, then fades; the companion's pose follows the line's animation and
 * otherwise the real app state. Only the selected companion speaks. The line is announced politely. */
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { useEffect, useState } from "react";
import { Companion } from "@/components/companion/Companion";
import type { RahiiState } from "@/components/rahii/poses";
import { useAppStore } from "@/lib/store";
import { ANIMATION_TO_STATE, type ContentContext } from "@/lib/content/selector";
import { useMascotDialogue } from "@/lib/content/useContent";
import { COMPANION_INFO } from "@/lib/quotes";

const SHOW_MS = 7000;

export function MascotDialogue({
  context, baseState, themes, partySize, trigger = "", size = 72, side = "right", className = "",
}: {
  context: ContentContext | null; baseState: RahiiState; themes?: string[]; partySize?: number | null; trigger?: string;
  size?: 40 | 72 | 120 | 180; side?: "right" | "left"; className?: string;
}) {
  const companion = useAppStore((s) => s.companion);
  const line = useMascotDialogue(companion, context, { themes, partySize }, trigger);
  const [visible, setVisible] = useState(false);
  const reduce = useReducedMotion() ?? false;
  useEffect(() => {
    if (!line) return;
    setVisible(true);
    const t = setTimeout(() => setVisible(false), SHOW_MS);
    return () => clearTimeout(t);
  }, [line]);
  const anim = visible && line?.animation ? ANIMATION_TO_STATE[line.animation] : null;
  const state = (anim?.state as RahiiState | undefined) ?? baseState;
  return (
    <div className={`mascot-dialogue ${side === "left" ? "flex-row-reverse" : ""} ${className}`}>
      <Companion state={state} size={size} greet={Boolean(anim?.wave)} />
      <div aria-live="polite" className="min-w-0">
        <AnimatePresence>
          {visible && line && (
            <motion.p key={line.id} className="dialogue-line" data-dialogue-id={line.id}
              lang={line.language === "hinglish" ? "hi-Latn" : "en"}
              initial={reduce ? false : { opacity: 0, x: side === "left" ? 6 : -6 }} animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0 }} transition={{ duration: 0.35 }}>
              <span className="sr-only">{COMPANION_INFO[companion].name} says: </span>
              {line.text}
            </motion.p>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
}
