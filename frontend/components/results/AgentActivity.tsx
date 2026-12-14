"use client";
/** "Your agent is planning" (D-016): the search run's real progress as steps. Each mode step reflects the
 * segments the backend actually searched for it (counts and provenance in the details below); connection and
 * ranking steps complete only when the run completes. Nothing here is simulated progress. */
import { Check, CircleNotch, Minus } from "@phosphor-icons/react";
import { motion, useReducedMotion } from "motion/react";
import type { SegmentProgress } from "@/lib/api/types";

type Step = { key: string; label: string; state: "done" | "active" | "waiting" | "skipped"; note?: string };

function modeStep(progress: SegmentProgress[], mode: string, label: string, running: boolean): Step {
  const segs = progress.filter((p) => p.mode === mode);
  if (!segs.length) return { key: mode, label, state: running ? "waiting" : "skipped", note: running ? undefined : "not searched" };
  const busy = segs.some((p) => p.state === "running");
  const found = segs.reduce((n, p) => n + p.count, 0);
  return { key: mode, label, state: busy ? "active" : "done", note: busy ? `${segs.length} segments` : `${found} found` };
}

export function AgentActivity({ progress, running, completed, hasBudget }: {
  progress: SegmentProgress[]; running: boolean; completed: boolean; hasBudget: boolean;
}) {
  const reduce = useReducedMotion() ?? false;
  const steps: Step[] = [
    modeStep(progress, "TRAIN", "Exploring trains", running),
    modeStep(progress, "FLIGHT", "Comparing flights", running),
    modeStep(progress, "BUS", "Checking buses", running),
    { key: "conn", label: "Evaluating connections", state: completed ? "done" : running ? "waiting" : "skipped" },
    ...(hasBudget ? [{ key: "budget", label: "Budget analysis", state: completed ? "done" : running ? "waiting" : "skipped" } as Step] : []),
    { key: "rank", label: "Ranking routes", state: completed ? "done" : running ? "waiting" : "skipped" },
  ];
  const done = steps.filter((s) => s.state === "done").length;
  return (
    <section aria-label="Agent activity" className="agent-activity">
      <div className="flex items-baseline justify-between gap-3">
        <h2 className="font-display text-lg">{running ? "Your agent is planning…" : completed ? "Planning complete" : "Planning stopped"}</h2>
        <p className="mono text-xs text-ink-muted" aria-live="polite">{done}/{steps.length} steps</p>
      </div>
      <div className="agent-bar" aria-hidden><motion.span animate={{ width: `${(done / steps.length) * 100}%` }} transition={{ duration: reduce ? 0 : 0.4 }} /></div>
      <ol className="agent-steps">
        {steps.map((s) => (
          <li key={s.key} data-state={s.state}>
            <span className="agent-icon" aria-hidden>
              {s.state === "done" ? <Check size={14} weight="bold" /> : s.state === "active" ? <CircleNotch size={14} className={reduce ? "" : "animate-spin"} /> : <Minus size={14} />}
            </span>
            <span>
              <span className="block text-sm font-medium">{s.label}</span>
              <span className="block text-xs text-ink-muted">
                {s.state === "done" ? "Done" : s.state === "active" ? "In progress" : s.state === "waiting" ? "Waiting" : "Skipped"}
                {s.note ? ` · ${s.note}` : ""}
              </span>
            </span>
          </li>
        ))}
      </ol>
    </section>
  );
}
