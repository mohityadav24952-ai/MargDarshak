"use client";
/** The home hero's companion spot (D-038). Rahii starts hidden: the spot shows a small invitation (a compass mark,
 * a soft glow and one travel line from the existing quote collection) and a "Meet Rahii" button. Summoning stores
 * the choice, removes the invitation and lets Rahii arrive in the same spot. The page reads complete either way. */
import { useEffect, useRef, useState, type ComponentProps } from "react";
import { RAHII_ENABLED } from "@/lib/features";

import { Rahii } from "@/components/rahii/Rahii";
import { rahiiStore, SERVER_SNAPSHOT, useRahiiSnapshot } from "@/components/rahii/runtime";
import { useTravelQuote } from "@/lib/content/useContent";

type RahiiProps = ComponentProps<typeof Rahii>;

export function summonRahii() {
  const s = rahiiStore();
  s.setPrefs({ hidden: false, hintSeen: true });
  // A real user action, so Rahii answers with the ordinary "hello" reaction.
  window.setTimeout(() => s.emit({ type: "user.poked" }), 700);
}

export function HeroCompanion(props: RahiiProps) {
  return RAHII_ENABLED ? <HeroCompanionOn {...props} /> : null;
}

function HeroCompanionOn(props: RahiiProps) {
  const live = useRahiiSnapshot();
  const [mounted, setMounted] = useState(false);
  const [arrived, setArrived] = useState(false);
  const wasHidden = useRef<boolean | null>(null);
  useEffect(() => setMounted(true), []);
  const snap = mounted ? live : SERVER_SNAPSHOT;
  const hidden = snap.prefs.hidden;

  useEffect(() => {
    if (!mounted) return;
    if (wasHidden.current === true && !hidden) setArrived(true);
    wasHidden.current = hidden;
  }, [mounted, hidden]);

  if (hidden) return <RahiiInvite />;
  return (
    <div className={`hero-rahii${arrived ? " is-arriving" : ""}`} data-testid="hero-rahii">
      <Rahii {...props} />
    </div>
  );
}

function CompassMark() {
  return (
    <svg viewBox="0 0 64 64" width="56" height="56" aria-hidden className="invite-compass">
      <circle cx="32" cy="32" r="27" fill="none" stroke="currentColor" strokeWidth="1.4" opacity="0.55" />
      <circle cx="32" cy="32" r="21" fill="none" stroke="currentColor" strokeWidth="0.8" strokeDasharray="1.5 4" opacity="0.7" />
      <path className="invite-needle" d="M32 9 L36 32 L32 55 L28 32 Z" fill="currentColor" />
      <path d="M32 9 L36 32 L28 32 Z" fill="#fff4d6" opacity="0.85" />
      <circle cx="32" cy="32" r="2.6" fill="#fff4d6" />
    </svg>
  );
}

function RahiiInvite() {
  const q = useTravelQuote("welcome");
  return (
    <div className="rahii-invite" id="rahii-invite" data-testid="rahii-invite">
      <span className="invite-glow" aria-hidden />
      <CompassMark />
      <p className="invite-title">Your little travel companion is waiting.</p>
      {q && <p className="invite-quote" lang={q.language === "hinglish" ? "hi-Latn" : "en"}>{q.text}</p>}
      <button type="button" className="invite-btn" onClick={summonRahii}>Meet Rahii</button>
    </div>
  );
}

/** One gentle hint, the first time the visitor scrolls past the hero while Rahii is still hidden. */
export function RahiiScrollHint() {
  return RAHII_ENABLED ? <RahiiScrollHintOn /> : null;
}

function RahiiScrollHintOn() {
  const live = useRahiiSnapshot();
  const [mounted, setMounted] = useState(false);
  const [show, setShow] = useState(false);
  useEffect(() => setMounted(true), []);
  const eligible = mounted && live.prefs.hidden && !live.prefs.hintSeen;

  useEffect(() => {
    if (!eligible) return;
    const onScroll = () => {
      if (window.scrollY < 320) return;
      window.removeEventListener("scroll", onScroll);
      setShow(true);
      rahiiStore().setPrefs({ hintSeen: true });
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, [eligible]);

  useEffect(() => {
    if (!show) return;
    const t = window.setTimeout(() => setShow(false), 8000);
    return () => window.clearTimeout(t);
  }, [show]);

  if (!show) return null;
  const go = () => {
    setShow(false);
    const el = document.getElementById("rahii-invite");
    el?.scrollIntoView({ behavior: "smooth", block: "center" });
    el?.querySelector<HTMLButtonElement>(".invite-btn")?.focus({ preventScroll: true });
  };
  return (
    <div className="rahii-hint" role="status" data-testid="rahii-hint">
      <svg viewBox="0 0 80 60" width="64" height="48" aria-hidden className="hint-arrow">
        <path d="M10,54 C14,26 36,10 66,8" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
        <path d="M56,2 L68,8 L58,17" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      <button type="button" className="hint-text" onClick={go}>Your travel companion is waiting here.</button>
      <button type="button" className="hint-close" aria-label="Dismiss" onClick={() => setShow(false)}>×</button>
    </div>
  );
}
