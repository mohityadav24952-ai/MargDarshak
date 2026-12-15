"use client";
/** Search activity (cinematic stage 3, D-023). One panel for what the search run really reports: every route
 * segment the backend looked up, grouped by mode, with its state, counts, provenance and notes; then one coarse
 * "combining" step whose state follows the run (active only once no segment is still running) and whose summary
 * is the engine's own counters (run.stats). No step, percentage or reason is invented. Only the one summary
 * sentence is aria-live, so a screen reader hears a change of phase, not every segment. */
import { AirplaneTilt, Bus, Check, CircleNotch, Clock, Minus, Path, Train, WarningCircle } from "@phosphor-icons/react";
import { motion, useReducedMotion } from "motion/react";
import type { RunOut, SegmentProgress } from "@/lib/api/types";
import { placeName } from "@/lib/format";
import { ProvenanceBadge } from "@/components/provenance/ProvenanceBadge";

const MODES = [
  { mode: "TRAIN", label: "Trains", Icon: Train },
  { mode: "FLIGHT", label: "Flights", Icon: AirplaneTilt },
  { mode: "BUS", label: "Buses", Icon: Bus },
] as const;

/** Engine rejection counters (route_engine/combine.py) in the traveller's words. */
const REJECTED: Record<string, string> = {
  buffer: "connection too tight",
  wait: "wait between legs too long",
  window: "departs outside your time window",
  budget: "over your budget",
  deadline: "arrives after your deadline",
};

type RowState = SegmentProgress["state"];
const STATE_TEXT: Record<RowState, string> = { running: "Searching", done: "Found", empty: "None found", not_searched: "Not searched" };

function segParts(s: string): { route: string; date?: string } {
  const [pair = "", date] = s.split("@");
  const [a = "", b = ""] = pair.split(">");
  return { route: `${placeName(a)} to ${placeName(b)}`, date };
}

function shortDate(iso?: string): string | undefined {
  if (!iso) return undefined;
  const d = new Date(`${iso}T12:00:00+05:30`);
  if (Number.isNaN(d.getTime())) return iso;
  return new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", timeZone: "Asia/Kolkata" }).format(d);
}

function StateIcon({ state, reduce }: { state: RowState | "waiting"; reduce: boolean }) {
  if (state === "running") return <CircleNotch size={14} className={reduce ? "" : "animate-spin"} />;
  if (state === "done") return <Check size={14} weight="bold" />;
  if (state === "empty") return <Minus size={14} weight="bold" />;
  if (state === "not_searched") return <WarningCircle size={14} weight="bold" />;
  return <Clock size={14} />;
}

function seconds(a?: string | null, b?: string | null): number | null {
  if (!a || !b) return null;
  const ms = new Date(b).getTime() - new Date(a).getTime();
  return Number.isFinite(ms) && ms >= 0 ? Math.max(1, Math.round(ms / 1000)) : null;
}

function num(v: unknown): number {
  return typeof v === "number" && Number.isFinite(v) ? v : 0;
}

export function SearchActivity({ run }: { run: RunOut }) {
  const reduce = useReducedMotion() ?? false;
  const progress = run.progress;
  const running = run.status === "running" || run.status === "queued";
  const completed = run.status === "completed";
  const resolved = progress.filter((p) => p.state !== "running").length;
  const segmentsBusy = progress.some((p) => p.state === "running");
  const combineState: "waiting" | "running" | "done" | "not_searched" =
    completed ? "done" : running ? (progress.length > 0 && !segmentsBusy ? "running" : "waiting") : "not_searched";

  const took = seconds(run.started_at, run.finished_at);
  const notSearched = progress.filter((p) => p.state === "not_searched").length;
  const summary =
    run.status === "queued" ? "Waiting for the search to start."
    : running ? (progress.length === 0 ? "Starting the search…"
      : segmentsBusy ? `Searching: ${resolved} of ${progress.length} route segments checked.`
      : "All segments checked. Combining legs into journeys…")
    : completed ? `Search finished: ${progress.length} route segments checked${took ? ` in ${took} s` : ""}.`
    : "The search stopped before it finished.";

  const stats = run.stats ?? {};
  const candidates = num(stats.candidates);
  const rejected = Object.entries(REJECTED)
    .map(([k, text]) => ({ text, n: num(stats[k]) }))
    .filter((r) => r.n > 0)
    .sort((a, b) => b.n - a.n);

  const lanes = MODES.map((m) => ({ ...m, segs: progress.filter((p) => p.mode === m.mode) })).filter((l) => l.segs.length > 0);
  const otherSegs = progress.filter((p) => !MODES.some((m) => m.mode === p.mode));

  return (
    <section aria-labelledby="activity-h" className="activity" data-status={run.status}>
      <header className="activity-head">
        <h2 id="activity-h" className="activity-title">{running ? "Planning your journey" : completed ? "How this plan was found" : "Search stopped"}</h2>
        <p className="activity-summary" aria-live="polite">{summary}</p>
        {progress.length > 0 && (
          <div className="activity-track" aria-hidden>
            <motion.span
              initial={false}
              animate={{ scaleX: completed ? 1 : resolved / Math.max(progress.length, 1) }}
              transition={{ duration: reduce ? 0 : 0.5, ease: [0.22, 1, 0.36, 1] }}
            />
          </div>
        )}
      </header>

      {progress.length > 0 && (
        <details className="activity-details" open={running || undefined}>
          <summary>{running ? "Segments being searched" : `Segments searched (${progress.length})`}</summary>
          <div className="activity-lanes">
            {[...lanes, ...(otherSegs.length ? [{ mode: "OTHER", label: "Other", Icon: Path, segs: otherSegs }] : [])].map(({ mode, label, Icon, segs }) => {
              const found = segs.reduce((n, p) => n + p.count, 0);
              const sim = segs.reduce((n, p) => n + p.simulated_count, 0);
              return (
                <div key={mode} className="activity-lane">
                  <h3 className="activity-lane-h">
                    <Icon aria-hidden size={18} />
                    <span>{label}</span>
                    <span className="activity-lane-count">{found} real{sim ? `, ${sim} demo` : ""}</span>
                  </h3>
                  <ul>
                    {segs.map((p) => {
                      const { route, date } = segParts(p.segment);
                      return (
                        <li key={`${p.mode}-${p.segment}`} data-state={p.state} className="activity-seg">
                          <span className="activity-icon" aria-hidden><StateIcon state={p.state} reduce={reduce} /></span>
                          <span className="activity-seg-main">
                            <span className="activity-seg-route">{route}{date ? <span className="activity-seg-date"> {shortDate(date)}</span> : null}</span>
                            <span className="activity-seg-meta">
                              <span>{STATE_TEXT[p.state]}{p.state === "done" || p.state === "empty" ? `: ${p.count} real${p.simulated_count ? `, ${p.simulated_count} demo` : ""}` : ""}</span>
                              {p.state === "not_searched" && <span>Skipped when the time budget ran out</span>}
                              {p.notes.map((n) => <span key={n}>{n}</span>)}
                            </span>
                            {p.provenance && <span className="activity-seg-badge"><ProvenanceBadge tag={{ label: p.provenance }} /></span>}
                          </span>
                        </li>
                      );
                    })}
                  </ul>
                </div>
              );
            })}
          </div>
        </details>
      )}

      <div className="activity-combine" data-state={combineState}>
        <span className="activity-icon" aria-hidden><StateIcon state={combineState} reduce={reduce} /></span>
        <div className="min-w-0">
          <p className="activity-seg-route">Combining legs and ranking journeys</p>
          {combineState === "done" ? (
            <div className="activity-seg-meta">
              <span>{run.options.length} {run.options.length === 1 ? "journey" : "journeys"} kept{candidates ? ` from ${candidates} assembled` : ""}</span>
              {notSearched > 0 && <span>{notSearched} {notSearched === 1 ? "segment was" : "segments were"} not searched</span>}
            </div>
          ) : (
            <p className="activity-seg-meta"><span>{combineState === "running" ? "In progress" : combineState === "waiting" ? "Starts when every segment is checked" : "Did not run"}</span></p>
          )}
          {combineState === "done" && rejected.length > 0 && (
            <ul className="activity-rejected" aria-label="Combinations left out">
              {rejected.map((r) => <li key={r.text}><span className="mono">{r.n}</span> left out: {r.text}</li>)}
            </ul>
          )}
        </div>
      </div>
    </section>
  );
}
