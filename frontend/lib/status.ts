/** Leg / journey / booking status wording (text + icon; never colour alone). */
export const LEG_STATUS: Record<string, string> = {
  NOT_STARTED: "Not booked yet",
  AWAITING_INFO: "Needs details",
  AWAITING_APPROVAL: "Waiting for your approval",
  PROCESSING: "Booking…",
  HANDOFF_REQUIRED: "Book on supplier site",
  AWAITING_EXTERNAL_CONFIRMATION: "Waiting for your confirmation",
  CONFIRMED: "Confirmed",
  FAILED: "Failed",
  DISRUPTED: "Disrupted by operator",
  CANCELLATION_PENDING_APPROVAL: "Cancellation awaiting approval",
  CANCELLING: "Cancelling…",
  CANCELLED: "Cancelled",
  CANCEL_FAILED: "Cancellation failed",
  REPLACED: "Replaced",
};

export const JOURNEY_STATUS: Record<string, string> = {
  NOT_STARTED: "Not booked",
  IN_PROGRESS: "Booking in progress",
  PARTIALLY_BOOKED: "Partly booked",
  FULLY_BOOKED: "Fully booked",
  AT_RISK: "At risk",
  RECOVERING: "Recovering",
  COMPLETED: "Completed",
  CANCELLED: "Cancelled",
};

export const SOURCE: Record<string, string> = {
  SUPPLIER: "Confirmed by supplier",
  SANDBOX: "Sandbox confirmation (test)",
  SIMULATED: "Demo booking, no ticket issued",
  USER_REPORTED: "Reported by you",
};

export type Tone = "ok" | "warn" | "bad" | "neutral" | "busy";

export function legTone(status: string): Tone {
  if (status === "CONFIRMED" || status === "CANCELLED") return "ok";
  if (["FAILED", "DISRUPTED", "CANCEL_FAILED"].includes(status)) return "bad";
  if (["PROCESSING", "CANCELLING"].includes(status)) return "busy";
  if (["AWAITING_APPROVAL", "CANCELLATION_PENDING_APPROVAL", "AWAITING_EXTERNAL_CONFIRMATION", "HANDOFF_REQUIRED"].includes(status))
    return "warn";
  return "neutral";
}

/** Journey status tone (derived by the backend; the UI only words it). */
export function journeyTone(status: string): Tone {
  if (status === "FULLY_BOOKED" || status === "COMPLETED") return "ok";
  if (status === "AT_RISK" || status === "RECOVERING") return "bad";
  if (status === "IN_PROGRESS") return "busy";
  if (status === "PARTIALLY_BOOKED") return "warn";
  return "neutral";
}
