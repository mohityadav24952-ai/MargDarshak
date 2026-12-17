"use client";
/** One contextual Rahii slot per screen (D-024). `primary` (home, results, journey, recovery, wake screen) shows
 * reactions and the speech bubble, says a line when the screen's context changes, and owns the only screen-reader
 * announcement region (critical and outcome lines only; the page's own text carries every fact). `compact` (chat)
 * mirrors the mood only. Mood comes from the screen's real facts; reactions come from typed events via the store.
 * The page stays complete without Rahii: hiding it in settings leaves an empty slot of the same size. */
import { useEffect, useRef, useState } from "react";
import { RAHII_ENABLED } from "@/lib/features";

import type { ContentContext } from "@/lib/content/selector";
import { resolveMood, type AppFacts } from "./engine/context.ts";
import { present } from "./engine/machine.ts";
import { RahiiSvg } from "./character/RahiiSvg";
import { rahiiStore, SERVER_SNAPSHOT, useRahiiSnapshot } from "./runtime";
import type { OutfitId } from "./character/wardrobe.ts";
import { outfitOf } from "./useOutfit.ts";

type Props = {
  facts?: AppFacts;
  size?: 40 | 72 | 120 | 180;
  variant?: "primary" | "compact";
  side?: "left" | "right";
  /** Content context for a line when it (or `contextKey`) changes; null = stay quiet. */
  context?: ContentContext | null;
  contextKey?: string;
  themes?: string[];
  partySize?: number | null;
  className?: string;
  /** A context outfit from the screen's real facts (D-038), e.g. outfitHint({ categories }). */
  outfitHint?: OutfitId | null;
};

export function Rahii(props: Props) {
  return RAHII_ENABLED ? <RahiiSlot {...props} /> : null;
}

function RahiiSlot({ facts = {}, size = 72, variant = "primary", side = "right", context = null, contextKey = "",
  themes, partySize, className = "", outfitHint = null }: Props) {
  const live = useRahiiSnapshot();
  const [mounted, setMounted] = useState(false);
  const [blink, setBlink] = useState(0);
  const [inView, setInView] = useState(true);
  const ref = useRef<HTMLDivElement>(null);
  const primary = variant === "primary";
  const snap = mounted ? live : SERVER_SNAPSHOT;

  useEffect(() => { setMounted(true); setBlink(Math.floor(Math.random() * 7000)); }, []);
  useEffect(() => (primary ? rahiiStore().mountPrimary() : undefined), [primary]);

  // Pause every loop while Rahii is off screen.
  useEffect(() => {
    const el = ref.current;
    if (!el || typeof IntersectionObserver === "undefined") return;
    const io = new IntersectionObserver(([e]) => setInView(Boolean(e?.isIntersecting)), { rootMargin: "40px" });
    io.observe(el);
    return () => io.disconnect();
  }, []);

  // A line when the screen's meaning changes (the old MascotDialogue behaviour, now through the speech rules).
  const themeKey = (themes ?? []).join(",");
  useEffect(() => {
    if (!primary || !mounted) return;
    rahiiStore().sayContext(context, { themes, partySize });
  }, [primary, mounted, context, contextKey, themeKey, partySize]); // eslint-disable-line react-hooks/exhaustive-deps

  const mood = resolveMood({ ...facts, typing: primary ? snap.typing || facts.typing : facts.typing,
    idleMs: snap.idle ? Number.POSITIVE_INFINITY : 0 });
  const p = present(mood, primary ? snap.arb.active : null);
  const state = facts.waking ? "waking" : (p.reaction ?? mood);
  const outfit = outfitOf(snap, outfitHint);

  if (snap.prefs.hidden) {
    return <div ref={ref} className={`mascot-dialogue rahii-slot ${className}`} data-variant={variant} data-rahii-hidden="" />;
  }

  const bubble = primary && snap.prefs.speech ? snap.bubble : null;
  return (
    <div ref={ref} className={`mascot-dialogue rahii-slot ${side === "left" ? "flex-row-reverse" : ""} ${className}`}
      data-variant={variant} data-typing={snap.typing ? "" : undefined}>
      {primary ? (
        <button type="button" className="rahii-poke" aria-label="Rahii, your travel companion: say hello"
          onClick={() => rahiiStore().emit({ type: "user.poked" })}>
          <RahiiSvg expression={p.expression} motions={p.motions} motionKey={p.reactionId} size={size} outfit={outfit}
            paused={snap.hidden || !inView} reduced={snap.prefs.motion === "reduced"} blinkDelayMs={blink}
            dataAttrs={{ "data-companion": "rahii", "data-companion-state": state, "data-rahii": variant,
              "data-rh-mood": mood, "data-rh-reaction": p.reaction ?? undefined }} />
        </button>
      ) : (
        <RahiiSvg expression={p.expression} motions={p.motions} size={size} outfit={outfit} paused={snap.hidden || !inView}
          reduced={snap.prefs.motion === "reduced"} blinkDelayMs={blink}
          dataAttrs={{ "data-companion": "rahii", "data-companion-state": state, "data-rahii": variant, "data-rh-mood": mood }} />
      )}
      {primary && (
        <div className="min-w-0">
          {bubble && (
            <p key={bubble.id} className="dialogue-line rahii-bubble" aria-hidden="true" lang={bubble.lang}
              data-dialogue-id={bubble.entryId}>
              {bubble.text}
            </p>
          )}
          <p className="sr-only" aria-live="polite">
            {snap.announcement ? `Rahii says: ${snap.announcement.text}` : ""}
          </p>
        </div>
      )}
    </div>
  );
}
