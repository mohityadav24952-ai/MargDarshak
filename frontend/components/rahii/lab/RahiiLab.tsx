"use client";
/** Rahii preview lab (dev only, D-024). Everything here uses an isolated store with a fake clock and fixture event
 * payloads; nothing reaches the app's Rahii, the API or storage. Panels: character, motion, behaviour, speech. */
import { useMemo, useRef, useState, useSyncExternalStore } from "react";
import rahiiLines from "@content/mascot_dialogues/rahii.json";
import eventLines from "@content/mascot_dialogues/rahii_events.json";
import type { ContentContext, ContentEntry } from "@/lib/content/selector";
import { RahiiSvg } from "../character/RahiiSvg";
import { EXPRESSIONS } from "../character/expressions.ts";
import { OUTFITS, OUTFIT_LABEL, type OutfitId } from "../character/outfits.tsx";
import { createRahiiStore } from "../store.ts";
import { seeded } from "../engine/rng.ts";
import { present } from "../engine/machine.ts";
import { EVENT_TYPES, type RahiiEvent, type RahiiEventType } from "../engine/events.ts";
import { REACTIONS } from "../engine/config.ts";
import type { ExpressionId, Mood, MotionId } from "../engine/types.ts";

const ENTRIES = [...(rahiiLines as ContentEntry[]), ...(eventLines as ContentEntry[])];
const EXPRESSION_IDS = Object.keys(EXPRESSIONS) as ExpressionId[];
const MOTIONS: MotionId[] = ["wave", "greet", "farewell", "point", "wingRaise", "flutter", "think", "hop", "happyBounce",
  "celebrate", "nod", "land"];
const MOODS: Mood[] = ["calm", "busy", "attentive", "concerned", "resting"];
const CONTEXTS = [...new Set(ENTRIES.flatMap((e) => e.contexts))].sort() as ContentContext[];
const BACKGROUNDS = { night: "var(--page, #0a1324)", panel: "var(--panel, #111c33)", light: "#f4ecdc" } as const;

function sample(t: RahiiEventType, n: number): RahiiEvent {
  const j = "lab-journey";
  const all: Record<RahiiEventType, RahiiEvent> = {
    "planner.opened": { type: t as "planner.opened", firstVisit: n % 2 === 0 },
    "planner.origin_set": { type: "planner.origin_set", placeId: `origin-${n}` },
    "planner.destination_set": { type: "planner.destination_set", placeId: `dest-${n}` },
    "planner.submitted": { type: "planner.submitted", searchId: `s-${n}` },
    "search.slow": { type: "search.slow", runId: "r-lab" },
    "search.completed": { type: "search.completed", runId: `r-${n}`, count: 4, hasRecommended: true },
    "search.failed": { type: "search.failed", runId: `r-${n}` },
    "search.interrupted": { type: "search.interrupted", runId: `r-${n}` },
    "results.sorted": { type: "results.sorted", by: n % 2 ? "price" : "duration" },
    "results.compared": { type: "results.compared" },
    "option.opened": { type: "option.opened", optionId: `o-${n}`, risk: n % 2 ? "RISKY" : "SAFE" },
    "option.details_opened": { type: "option.details_opened", mode: "TRAIN" },
    "option.last_mile_opened": { type: "option.last_mile_opened" },
    "booking.started": { type: "booking.started", journeyId: j },
    "booking.leg_confirmed": { type: "booking.leg_confirmed", journeyId: j, legId: `leg-${n}`, source: "SIMULATED" },
    "booking.all_confirmed": { type: "booking.all_confirmed", journeyId: j },
    "booking.failed": { type: "booking.failed", journeyId: j, legId: `leg-f${n}` },
    "recovery.opened": { type: "recovery.opened", journeyId: j, caseId: `case-${n}` },
    "recovery.option_chosen": { type: "recovery.option_chosen", journeyId: j, caseId: "case-lab" },
    "recovery.resolved": { type: "recovery.resolved", journeyId: j, caseId: "case-lab" },
    "journey.upcoming": { type: "journey.upcoming", journeyId: j },
    "journey.completed": { type: "journey.completed", journeyId: j },
    "app.awake": { type: "app.awake" },
    "user.poked": { type: "user.poked" },
    "user.returned": { type: "user.returned", awayMs: 45 * 60_000 },
    "mode.switched": { type: "mode.switched", demo: n % 2 === 0 },
    "ambient.idle": { type: "ambient.idle", kind: (["glance", "tilt", "hop"] as const)[n % 3]! },
  };
  return all[t];
}

function Panel({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="panel grid gap-4 p-5" aria-label={title}>
      <h2 className="text-lg font-semibold">{title}</h2>
      {children}
    </section>
  );
}

function CharacterPanel() {
  const [bg, setBg] = useState<keyof typeof BACKGROUNDS>("night");
  return (
    <Panel title="Character: every expression, sizes, backgrounds">
      <div className="flex flex-wrap gap-2" role="group" aria-label="Background">
        {(Object.keys(BACKGROUNDS) as (keyof typeof BACKGROUNDS)[]).map((k) => (
          <button key={k} className="btn px-3 py-1" aria-pressed={bg === k} onClick={() => setBg(k)}>{k}</button>
        ))}
      </div>
      <div className="grid gap-3" style={{ gridTemplateColumns: "repeat(auto-fill, minmax(140px, 1fr))", background: BACKGROUNDS[bg], padding: 12, borderRadius: 14 }}>
        {EXPRESSION_IDS.map((e) => (
          <figure key={e} className="grid justify-items-center gap-1">
            <RahiiSvg expression={e} size={120} />
            <figcaption className="text-sm" style={{ color: bg === "light" ? "#1a2945" : undefined }}>{e}</figcaption>
          </figure>
        ))}
      </div>
      <div className="flex flex-wrap items-end gap-6" style={{ background: BACKGROUNDS[bg], padding: 12, borderRadius: 14 }}>
        {[40, 72, 120, 180].map((s) => <RahiiSvg key={s} expression="neutral" size={s} />)}
      </div>
    </Panel>
  );
}

function MotionPanel() {
  const [expr, setExpr] = useState<ExpressionId>("neutral");
  const [motions, setMotions] = useState<MotionId[]>([]);
  const [key, setKey] = useState(0);
  const [reduced, setReduced] = useState(false);
  const [paused, setPaused] = useState(false);
  const play = (m: MotionId[]) => { setMotions(m); setKey((k) => k + 1); };
  return (
    <Panel title="Motion: play, replay, chain, interrupt">
      <div className="flex flex-wrap items-center gap-3">
        <label className="flex items-center gap-2">Expression
          <select value={expr} onChange={(e) => setExpr(e.target.value as ExpressionId)}>
            {EXPRESSION_IDS.map((e) => <option key={e}>{e}</option>)}
          </select>
        </label>
        <label className="flex items-center gap-2"><input type="checkbox" checked={reduced} onChange={(e) => setReduced(e.target.checked)} /> Reduced motion</label>
        <label className="flex items-center gap-2"><input type="checkbox" checked={paused} onChange={(e) => setPaused(e.target.checked)} /> Paused</label>
      </div>
      <div className="flex flex-wrap gap-2">
        {MOTIONS.map((m) => <button key={m} className="btn px-3 py-1" onClick={() => play([m])}>{m}</button>)}
        <button className="btn px-3 py-1" onClick={() => play(["celebrate", "land"])}>celebrate + land</button>
        <button className="btn px-3 py-1" onClick={() => play(["point", "nod"])}>point + nod</button>
        <button className="btn px-3 py-1" onClick={() => play([])}>stop</button>
      </div>
      <div className="flex justify-center" style={{ background: BACKGROUNDS.night, padding: 16, borderRadius: 14 }}>
        <RahiiSvg expression={expr} motions={motions} motionKey={key} size={180} reduced={reduced} paused={paused} />
      </div>
      <p className="text-sm text-ink-muted">Playing: {motions.join(" + ") || "ambient only (breathing, blinking, scarf)"}</p>
    </Panel>
  );
}

function BehaviourPanel() {
  const clock = useRef(0);
  const [, force] = useState(0);
  const lab = useMemo(() => createRahiiStore({ now: () => clock.current, rng: seeded(42), seed: 42, entries: ENTRIES, storage: null }), []);
  const snap = useSyncExternalStore(lab.subscribe, lab.getSnapshot, lab.getSnapshot);
  const [type, setType] = useState<RahiiEventType>("search.completed");
  const [mood, setMood] = useState<Mood>("calm");
  const n = useRef(0);
  const [log, setLog] = useState<string[]>([]);
  const fire = (times = 1) => {
    for (let i = 0; i < times; i += 1) {
      const d = lab.emit(sample(type, n.current));
      setLog((l) => [`${clock.current} ms  ${type} → ${d.kind}${"reason" in d ? ` (${d.reason})` : ""}`, ...l].slice(0, 12));
    }
  };
  const advance = (ms: number) => { clock.current += ms; lab.tick(); force((x) => x + 1); };
  const p = present(mood, snap.arb.active);
  const a = snap.arb.active;
  return (
    <Panel title="Behaviour: events, priority, queue, dedupe, cooldowns (fake clock)">
      <div className="flex flex-wrap items-center gap-3">
        <label className="flex items-center gap-2">Event
          <select value={type} onChange={(e) => setType(e.target.value as RahiiEventType)}>
            {EVENT_TYPES.map((t) => <option key={t}>{t}</option>)}
          </select>
        </label>
        <button className="btn btn-primary px-3 py-1" onClick={() => fire()}>Fire</button>
        <button className="btn px-3 py-1" onClick={() => fire(2)}>Fire twice (dedupe)</button>
        <button className="btn px-3 py-1" onClick={() => { n.current += 1; }}>New payload</button>
        <label className="flex items-center gap-2">Mood
          <select value={mood} onChange={(e) => setMood(e.target.value as Mood)}>{MOODS.map((m) => <option key={m}>{m}</option>)}</select>
        </label>
      </div>
      <div className="flex flex-wrap gap-2">
        {[300, 1000, 2500, 10_000, 60_000].map((ms) => <button key={ms} className="btn px-3 py-1" onClick={() => advance(ms)}>+{ms / 1000} s</button>)}
        <button className="btn px-3 py-1" onClick={() => lab.setHidden(!snap.hidden)}>{snap.hidden ? "Show tab" : "Hide tab"}</button>
        <button className="btn px-3 py-1" onClick={() => lab.setTyping(!snap.typing)}>{snap.typing ? "Stop typing" : "Start typing"}</button>
        <button className="btn px-3 py-1" onClick={() => lab.route(`/lab/${clock.current}`, null)}>Change route</button>
        <button className="btn px-3 py-1" onClick={() => lab.reset()}>Reset</button>
      </div>
      <div className="grid gap-4 md:grid-cols-[200px_1fr]">
        <div className="grid justify-items-center gap-2" style={{ background: BACKGROUNDS.night, padding: 12, borderRadius: 14 }}>
          <RahiiSvg expression={p.expression} motions={p.motions} motionKey={p.reactionId} size={160} />
          {snap.bubble && <p className="dialogue-line" style={{ margin: 0 }} lang={snap.bubble.lang}>{snap.bubble.text}</p>}
        </div>
        <dl className="grid gap-1 text-sm" style={{ gridTemplateColumns: "auto 1fr" }}>
          <dt className="text-ink-muted">Clock</dt><dd className="mono">{clock.current} ms</dd>
          <dt className="text-ink-muted">Active</dt>
          <dd>{a ? `${a.reaction} (P${a.priority}, ${a.scope}) ends in ${a.endsAt - clock.current} ms` : "none"}</dd>
          <dt className="text-ink-muted">Expression</dt><dd>{p.expression}; motions {p.motions.join(", ") || "none"}</dd>
          <dt className="text-ink-muted">Queue</dt>
          <dd>{snap.arb.queue.length ? snap.arb.queue.map((q) => `${q.reaction} P${q.priority} expires in ${q.expiresAt - clock.current} ms`).join("; ") : "empty"}</dd>
          <dt className="text-ink-muted">Cooldowns</dt>
          <dd>{Object.entries(snap.arb.coolUntil).filter(([, t]) => t > clock.current).map(([k, t]) => `${k} ${t - clock.current} ms`).join("; ") || "none"}</dd>
          <dt className="text-ink-muted">Tab / typing</dt><dd>{snap.hidden ? "hidden" : "visible"} / {snap.typing ? "typing" : "not typing"}</dd>
          <dt className="text-ink-muted">Announced</dt><dd>{snap.announcement?.text ?? "nothing (only critical and outcome lines are announced)"}</dd>
          <dt className="text-ink-muted">Log</dt><dd><ol className="grid gap-0.5">{log.map((l, i) => <li key={i} className="mono">{l}</li>)}</ol></dd>
        </dl>
      </div>
      <p className="text-sm text-ink-muted">Durations: {Object.entries(REACTIONS).map(([k, v]) => `${k} ${v.durationMs} ms`).join(", ")}</p>
    </Panel>
  );
}

function SpeechPanel() {
  const [ctx, setCtx] = useState<ContentContext>("welcome");
  const [narrow, setNarrow] = useState(false);
  const lines = ENTRIES.filter((e) => e.enabled && e.contexts.includes(ctx) && (!e.mascot || e.mascot === "rahii"));
  const longest = [...lines].sort((a, b) => b.text.length - a.text.length)[0];
  return (
    <Panel title="Speech: every line per context, bubble placement">
      <div className="flex flex-wrap items-center gap-3">
        <label className="flex items-center gap-2">Context
          <select value={ctx} onChange={(e) => setCtx(e.target.value as ContentContext)}>{CONTEXTS.map((c) => <option key={c}>{c}</option>)}</select>
        </label>
        <label className="flex items-center gap-2"><input type="checkbox" checked={narrow} onChange={(e) => setNarrow(e.target.checked)} /> Phone width (320 px)</label>
      </div>
      <ul className="grid gap-1 text-sm">
        {lines.map((e) => <li key={e.id}><span className="mono text-ink-muted">{e.id}</span> <span lang={e.language === "hinglish" ? "hi-Latn" : "en"}>{e.text}</span></li>)}
      </ul>
      {longest && (
        <div style={{ width: narrow ? 320 : "100%", background: BACKGROUNDS.night, padding: 12, borderRadius: 14 }}>
          <div className="mascot-dialogue rahii-slot">
            <RahiiSvg expression="happy" size={72} />
            <div className="min-w-0"><p className="dialogue-line" lang={longest.language === "hinglish" ? "hi-Latn" : "en"}>{longest.text}</p></div>
          </div>
        </div>
      )}
    </Panel>
  );
}

/** D-038 preview: the nine travel outfits on the one canonical body, each with the expression its mode would wear. */
const OUTFIT_FACE: Record<OutfitId, ExpressionId> = {
  explorer: "curious", mountain: "excited", beach: "happy", train: "attentive", sky: "excited",
  adventure: "confident", sleepy: "sleepy", celebration: "happy", rainy: "curious",
};
function WardrobePanel() {
  return (
    <section className="grid gap-3" aria-labelledby="wardrobe-h" data-testid="rahii-wardrobe">
      <h2 id="wardrobe-h" className="text-lg font-semibold">Wardrobe preview (same body, nine travel outfits)</h2>
      <ul className="grid gap-4" style={{ gridTemplateColumns: "repeat(auto-fill, minmax(150px, 1fr))" }}>
        {OUTFITS.map((o) => (
          <li key={o} className="grid justify-items-center gap-1 rounded-lg border border-line bg-surface p-3">
            <RahiiSvg expression={OUTFIT_FACE[o]} outfit={o} size={120} label={`Rahii, ${OUTFIT_LABEL[o]}`} />
            <span className="text-sm">{OUTFIT_LABEL[o]}</span>
          </li>
        ))}
      </ul>
      <div className="flex flex-wrap items-end gap-4" aria-label="Small sizes">
        {[64, 80, 100].map((n) => <RahiiSvg key={n} expression="happy" outfit="explorer" size={n} />)}
        {[64, 80].map((n) => <RahiiSvg key={`m${n}`} expression="excited" outfit="mountain" size={n} />)}
      </div>
    </section>
  );
}

export function RahiiLab() {
  return (
    <div className="grid gap-6">
      <header className="grid gap-1">
        <h1 className="text-2xl font-semibold">Rahii lab</h1>
        <p className="text-ink-muted">Development only. This page uses its own Rahii with a fake clock; nothing here reaches the app.</p>
      </header>
      <WardrobePanel />
      <CharacterPanel />
      <MotionPanel />
      <BehaviourPanel />
      <SpeechPanel />
    </div>
  );
}
