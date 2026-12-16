"use client";
/** Bridges from data the screens already have to typed Rahii events (D-024). They watch stored statuses and emit
 * only on a transition actually observed in this tab (never for a state that was already true when the page loaded,
 * except "a recovery case is open", which is a current fact). No API hooks are changed and nothing is invented:
 * journey events come from stored statuses and scheduled times, never from live vehicle positions. */
import { useEffect, useRef } from "react";
import type { JourneyOut, RunOut } from "@/lib/api/types";
import type { ContentContext } from "@/lib/content/selector";
import type { ConfirmationSource } from "./engine/events.ts";
import { emitRahii } from "./runtime";

const OPEN_RECOVERY = new Set(["OPEN", "OPTIONS_READY", "AWAITING_APPROVAL"]);

/** Home planner: a greeting once per session, curiosity when a place is chosen. */
export function usePlannerBridge(originId: string | null | undefined, destId: string | null | undefined) {
  const first = useRef(true);
  useEffect(() => {
    let firstVisit = false;
    try {
      firstVisit = !sessionStorage.getItem("rahii.greeted");
      sessionStorage.setItem("rahii.greeted", "1");
    } catch { /* private mode */ }
    emitRahii({ type: "planner.opened", firstVisit });
  }, []);
  useEffect(() => {
    if (first.current) return;
    if (originId) emitRahii({ type: "planner.origin_set", placeId: originId });
  }, [originId]);
  useEffect(() => {
    if (first.current) { first.current = false; return; }
    if (destId) emitRahii({ type: "planner.destination_set", placeId: destId });
  }, [destId]);
}

/** Search run: patience while it runs long, a reaction when it ends. */
export function useSearchBridge(run: RunOut | undefined) {
  const prev = useRef<string | null>(null);
  useEffect(() => {
    if (!run) return;
    const was = prev.current;
    prev.current = run.status;
    if (was === null || was === run.status) return;
    if (was !== "queued" && was !== "running") return;
    if (run.status === "completed") {
      const count = run.options?.length ?? 0;
      emitRahii({ type: "search.completed", runId: run.id, count, hasRecommended: count > 0 });
    } else if (run.status === "failed" || run.status === "stale") {
      emitRahii(run.interrupted ? { type: "search.interrupted", runId: run.id } : { type: "search.failed", runId: run.id });
    }
  }, [run]);

  const runId = run?.id;
  const running = run?.status === "running" || run?.status === "queued";
  const startedAt = run?.started_at ?? null;
  useEffect(() => {
    if (!runId || !running) return;
    const started = startedAt ? Date.parse(startedAt) : Date.now();
    const wait = Math.max(0, started + 12_000 - Date.now());
    const t = setTimeout(() => emitRahii({ type: "search.slow", runId }), wait);
    return () => clearTimeout(t);
  }, [runId, running, startedAt]);
}

const SOURCES = new Set<ConfirmationSource>(["SUPPLIER", "SANDBOX", "SIMULATED", "USER_REPORTED"]);

/** Journey: reactions to leg and journey status transitions seen in this tab. */
export function useJourneyBridge(j: JourneyOut | undefined) {
  const prev = useRef<{ status: string; legs: Map<string, string> } | null>(null);
  useEffect(() => {
    if (!j) return;
    const p = prev.current;
    prev.current = { status: j.status, legs: new Map(j.legs.map((l) => [l.id, l.status])) };
    if (j.open_recovery_case_id && (j.status === "AT_RISK" || j.status === "RECOVERING")) {
      emitRahii({ type: "recovery.opened", journeyId: j.id, caseId: j.open_recovery_case_id });
    }
    if (!p) {
      const start = j.start_at ? Date.parse(j.start_at) : NaN;
      if (j.status === "FULLY_BOOKED" && start > Date.now() && start - Date.now() < 24 * 3_600_000) {
        emitRahii({ type: "journey.upcoming", journeyId: j.id });
      }
      return;
    }
    for (const leg of j.legs) {
      const before = p.legs.get(leg.id);
      if (!before || before === leg.status) continue;
      if (leg.status === "PROCESSING") emitRahii({ type: "booking.started", journeyId: j.id });
      if (leg.status === "CONFIRMED") {
        const src = leg.active_booking?.confirmation_source as ConfirmationSource | undefined;
        emitRahii({ type: "booking.leg_confirmed", journeyId: j.id, legId: leg.id, source: src && SOURCES.has(src) ? src : "SUPPLIER" });
      }
      if (leg.status === "FAILED") emitRahii({ type: "booking.failed", journeyId: j.id, legId: leg.id });
    }
    if (p.status !== j.status) {
      if (j.status === "FULLY_BOOKED") emitRahii({ type: "booking.all_confirmed", journeyId: j.id });
      if (j.status === "COMPLETED") emitRahii({ type: "journey.completed", journeyId: j.id });
    }
  }, [j]);
}

/** Recovery case: attention while it is open, calm reassurance on progress. */
export function useRecoveryBridge(c: { id: string; journey_id: string; status: string } | undefined) {
  const prev = useRef<string | null>(null);
  useEffect(() => {
    if (!c) return;
    const was = prev.current;
    prev.current = c.status;
    if (was === null) {
      if (OPEN_RECOVERY.has(c.status)) emitRahii({ type: "recovery.opened", journeyId: c.journey_id, caseId: c.id });
      return;
    }
    if (was === c.status) return;
    if (c.status === "EXECUTING") emitRahii({ type: "recovery.option_chosen", journeyId: c.journey_id, caseId: c.id });
    if (c.status === "RESOLVED") emitRahii({ type: "recovery.resolved", journeyId: c.journey_id, caseId: c.id });
  }, [c]);
}

/** Content context for a journey from its stored statuses (backend JourneyStatus / LegStatus values). Outcome
 * contexts only when the stored status says so. */
export function journeyContext(j: JourneyOut): ContentContext | null {
  if (j.legs.some((l) => l.status === "FAILED")) return "booking_failure";
  switch (j.status) {
    case "FULLY_BOOKED": return "journey_confirmed";
    case "COMPLETED": return "journey_completed";
    case "AT_RISK": case "RECOVERING": return "recovery";
    case "BOOKING_IN_PROGRESS": case "PARTIALLY_BOOKED": return "booking_progress";
    case "PLANNED": return "route_selected";
    default: return null; // CANCELLED: stay quiet
  }
}

/** Mood facts for a journey screen. */
export function journeyFacts(j: JourneyOut) {
  return {
    journeyStatus: j.status,
    bookingBusy: j.active_saga?.status === "RUNNING" || j.legs.some((l) => l.status === "PROCESSING" || l.status === "CANCELLING"),
    legTrouble: j.legs.some((l) => l.status === "DISRUPTED" || l.status === "FAILED"),
    critical: true,
  };
}
