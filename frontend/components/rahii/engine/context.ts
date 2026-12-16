/** Mood from real app facts (statuses as the API returns them). No timers: the mood holds while the fact holds.
 * Replaces the old `rahiiStateFor` mapping for the new engine; the old mapping stays untouched for the current
 * companion until screens move over. Status values match backend/app/domain/enums.py. */
import { RAHII_CONFIG } from "./config.ts";
import type { Mood } from "./types.ts";

export type AppFacts = {
  /** The backend is still waking (WakeGate). */
  waking?: boolean;
  /** RunOut.status of the search on screen. */
  searchStatus?: "queued" | "running" | "completed" | "failed" | "stale" | null;
  /** JourneyOut.status of the journey on screen. */
  journeyStatus?: string | null;
  /** A saga is RUNNING or a leg is PROCESSING / CANCELLING on screen. */
  bookingBusy?: boolean;
  /** A leg on screen is DISRUPTED or FAILED. */
  legTrouble?: boolean;
  /** RecoveryOut.status of the case on screen. */
  recoveryStatus?: string | null;
  /** A text field near Rahii has focus. */
  typing?: boolean;
  /** Milliseconds since the last real input (Infinity if none yet). */
  idleMs?: number;
  /** Critical screens (booking, recovery) never rest. */
  critical?: boolean;
  /** Something Rahii's screen asked for is in flight (e.g. a chat reply). */
  working?: boolean;
  /** The screen's own request failed (its error state is shown). */
  error?: boolean;
};

const OPEN_RECOVERY = new Set(["OPEN", "OPTIONS_READY", "AWAITING_APPROVAL"]);
const TROUBLE_JOURNEY = new Set(["AT_RISK", "RECOVERING"]);

export function resolveMood(f: AppFacts): Mood {
  if (f.waking) return "resting";
  if (f.recoveryStatus === "EXECUTING" || f.bookingBusy) return "busy";
  if ((f.recoveryStatus && OPEN_RECOVERY.has(f.recoveryStatus)) || (f.journeyStatus && TROUBLE_JOURNEY.has(f.journeyStatus)) || f.legTrouble)
    return "concerned";
  if (f.error) return "concerned";
  if (f.searchStatus === "queued" || f.searchStatus === "running" || f.working) return "busy";
  if (f.typing) return "attentive";
  if (!f.critical && (f.idleMs ?? 0) >= RAHII_CONFIG.restAfterMs) return "resting";
  return "calm";
}
