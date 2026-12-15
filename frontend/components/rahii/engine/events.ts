/** Typed product events Rahii reacts to. Emit one only after the real state says it happened (a status read from
 * the API, or a mutation's success/error callback). Rahii is a UI companion, never a source of travel truth:
 * journey events are "by schedule" or from stored statuses, never live vehicle positions. */

export type LegRisk = "SAFE" | "TIGHT" | "RISKY";
export type TravelMode = "TRAIN" | "FLIGHT" | "BUS";
export type ConfirmationSource = "SUPPLIER" | "SANDBOX" | "SIMULATED" | "USER_REPORTED";

export type RahiiEvent =
  // Planner (home)
  | { type: "planner.opened"; firstVisit: boolean }
  | { type: "planner.origin_set"; placeId: string }
  | { type: "planner.destination_set"; placeId: string }
  | { type: "planner.submitted"; searchId: string }
  // Search run (from RunOut.status and stored timestamps)
  | { type: "search.slow"; runId: string }
  | { type: "search.completed"; runId: string; count: number; hasRecommended: boolean }
  | { type: "search.failed"; runId: string }
  | { type: "search.interrupted"; runId: string }
  // Results and route detail
  | { type: "results.sorted"; by: string }
  | { type: "results.compared" }
  | { type: "option.opened"; optionId: string; risk: LegRisk | null }
  | { type: "option.details_opened"; mode: TravelMode }
  | { type: "option.last_mile_opened" }
  // Booking (stored leg/journey statuses; mutation callbacks)
  | { type: "booking.started"; journeyId: string }
  | { type: "booking.leg_confirmed"; journeyId: string; legId: string; source: ConfirmationSource }
  | { type: "booking.all_confirmed"; journeyId: string }
  | { type: "booking.failed"; journeyId: string; legId: string }
  // Recovery (RecoveryOut.status)
  | { type: "recovery.opened"; journeyId: string; caseId: string }
  | { type: "recovery.option_chosen"; journeyId: string; caseId: string }
  | { type: "recovery.resolved"; journeyId: string; caseId: string }
  // Journey (scheduled times; stored status COMPLETED only)
  | { type: "journey.upcoming"; journeyId: string }
  | { type: "journey.completed"; journeyId: string }
  // App and user
  | { type: "app.awake" }
  | { type: "user.poked" }
  | { type: "user.returned"; awayMs: number }
  | { type: "mode.switched"; demo: boolean }
  | { type: "ambient.idle"; kind: "glance" | "hop" | "tilt" };

export type RahiiEventType = RahiiEvent["type"];

/** Every event type, for exhaustiveness tests and the preview lab. Kept in sync by the `satisfies` check below. */
export const EVENT_TYPES = [
  "planner.opened", "planner.origin_set", "planner.destination_set", "planner.submitted",
  "search.slow", "search.completed", "search.failed", "search.interrupted",
  "results.sorted", "results.compared", "option.opened", "option.details_opened", "option.last_mile_opened",
  "booking.started", "booking.leg_confirmed", "booking.all_confirmed", "booking.failed",
  "recovery.opened", "recovery.option_chosen", "recovery.resolved",
  "journey.upcoming", "journey.completed",
  "app.awake", "user.poked", "user.returned", "mode.switched", "ambient.idle",
] as const satisfies readonly RahiiEventType[];
