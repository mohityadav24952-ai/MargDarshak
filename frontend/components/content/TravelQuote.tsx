"use client";
/** A quiet editorial travel line (D-017). Changes only when its context/destination changes, with a short
 * crossfade; height is reserved so the layout never jumps. Original MargDarshak lines, so no author credit. */
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import type { ContentContext } from "@/lib/content/selector";
import { useTravelQuote } from "@/lib/content/useContent";

export function TravelQuote({ context, themes, partySize, className = "" }: {
  context: ContentContext; themes?: string[]; partySize?: number | null; className?: string;
}) {
  const q = useTravelQuote(context, { themes, partySize });
  const reduce = useReducedMotion() ?? false;
  return (
    <figure className={`travel-quote ${className}`} data-testid="travel-quote">
      <AnimatePresence mode="wait" initial={false}>
        {q && (
          <motion.div key={q.id} initial={reduce ? false : { opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
            transition={{ duration: 0.5 }}>
            <blockquote lang={q.language === "hinglish" ? "hi-Latn" : "en"} data-quote-id={q.id}>{q.text}</blockquote>
          </motion.div>
        )}
      </AnimatePresence>
      <figcaption>A thought for the road</figcaption>
    </figure>
  );
}
