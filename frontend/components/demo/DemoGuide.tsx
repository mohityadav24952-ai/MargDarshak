"use client";
/** "How to use Demo Centre" (D-045): a collapsible six-step guide above "Start over". Open by default; once someone
 * collapses it, that choice is remembered in this browser (localStorage, no personal data). */
import { useEffect, useState } from "react";
import { CaretDown, Info } from "@phosphor-icons/react";

const KEY = "md-demo-guide-closed";

const STEPS: { title: string; body: string }[] = [
  { title: "Choose a scenario", body: "Browse the scenarios above and pick the journey problem you want to explore." },
  { title: "Start the simulation", body: "Press Start scenario. MargDarshak builds the journey and runs its booking workflow through simulated suppliers." },
  { title: "Follow the journey", body: "On the journey page, watch the booking states, each travel leg, status updates and the history as the scenario moves on." },
  { title: "Explore failure and recovery", body: "Some scenarios cause a problem on purpose, such as a lost booking confirmation or a cancelled leg. See how MargDarshak notices it and reconciles or recovers." },
  { title: "Review the outcome", body: "Check the final journey status, the booking timeline, any recovery actions and the event history to see what happened." },
  { title: "Reset and try another", body: "When you are done, use Start over below to delete your demo journeys, then run another scenario." },
];

export function DemoGuide() {
  const [open, setOpen] = useState(true);
  useEffect(() => {
    try { if (localStorage.getItem(KEY) === "1") setOpen(false); } catch { /* storage blocked: stay open */ }
  }, []);
  const toggle = (next: boolean) => {
    setOpen(next);
    try { if (next) localStorage.removeItem(KEY); else localStorage.setItem(KEY, "1"); } catch { /* ignore */ }
  };
  return (
    <section aria-labelledby="guide-h" className="demo-guide">
      <h2 id="guide-h" className="demo-guide-head">
        <button type="button" className="demo-guide-toggle" aria-expanded={open} aria-controls="guide-body" onClick={() => toggle(!open)}>
          <span className="min-w-0">
            <span className="step-h block">How to use Demo Centre</span>
            <span className="demo-guide-sub">Explore MargDarshak&apos;s journey orchestration, booking workflows and recovery capabilities through interactive scenarios.</span>
          </span>
          <CaretDown aria-hidden size={20} className="demo-guide-caret" />
        </button>
      </h2>
      <div id="guide-body" hidden={!open} className="demo-guide-body">
        <ol className="demo-guide-steps">
          {STEPS.map((s, i) => (
            <li key={s.title}>
              <span className="step-n" aria-hidden>{i + 1}</span>
              <div className="min-w-0">
                <p className="demo-guide-title"><span className="sr-only">Step {i + 1}: </span>{s.title}</p>
                <p className="text-sm text-ink-muted">{s.body}</p>
              </div>
            </li>
          ))}
        </ol>
        <p className="demo-guide-note">
          <Info aria-hidden size={18} />
          <span>Demo Centre uses simulated travel inventory and booking events to demonstrate MargDarshak&apos;s workflows. These scenarios do not create real reservations, charge payments or confirm actual tickets.</span>
        </p>
      </div>
    </section>
  );
}
