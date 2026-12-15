/** Event → Intent. Pure: the same event always plans the same intent. Returns null when Rahii should not react
 * (the event is noted but not worth a reaction). Priorities: 0 critical, 1 outcome, 2 direct, 3 task, 4 context,
 * 5 ambient. Speech contexts reuse the existing dialogue catalogue (resources/content/mascot_dialogues/rahii.json);
 * outcome contexts (booking_success, booking_failure, journey_confirmed, journey_completed) come only from the
 * matching outcome events. */
import type { RahiiEvent } from "./events.ts";
import type { Intent } from "./types.ts";

const MIN = 60_000;
const DAY = 24 * 60 * MIN;

type Base = Omit<Intent, "source" | "cooldownKey" | "cooldownMs" | "dedupeMs" | "scope"> &
  Partial<Pick<Intent, "cooldownKey" | "cooldownMs" | "dedupeMs" | "scope">>;

function mk(e: RahiiEvent, b: Base): Intent {
  return {
    scope: "route",
    dedupeMs: 4_000,
    cooldownKey: b.reaction,
    cooldownMs: 0,
    source: e.type,
    ...b,
  };
}

export function planEvent(e: RahiiEvent): Intent | null {
  switch (e.type) {
    case "planner.opened":
      return mk(e, { reaction: "greeting", priority: 3, dedupeKey: "planner.opened", dedupeMs: 10 * MIN,
        speech: e.firstVisit ? "welcome" : "home" });
    case "planner.origin_set":
      return mk(e, { reaction: "curious", priority: 4, dedupeKey: `origin:${e.placeId}`, cooldownKey: "curious",
        cooldownMs: 20_000, speech: null, target: "origin" });
    case "planner.destination_set":
      return mk(e, { reaction: "excited", priority: 4, dedupeKey: `destination:${e.placeId}`, cooldownKey: "destination",
        cooldownMs: 20_000, speech: "destination_selected", target: "destination" });
    case "planner.submitted":
      return mk(e, { reaction: "confident", priority: 3, dedupeKey: `submitted:${e.searchId}`, speech: "journey_planning",
        scope: "global" });
    case "search.slow":
      return mk(e, { reaction: "patient", priority: 3, dedupeKey: `slow:${e.runId}`, dedupeMs: DAY, speech: "route_research" });
    case "search.completed":
      return e.count > 0
        ? mk(e, { reaction: e.hasRecommended ? "pointing" : "excited", priority: 3, dedupeKey: `done:${e.runId}`,
            dedupeMs: DAY, speech: "route_comparison", target: e.hasRecommended ? "recommended" : undefined })
        : mk(e, { reaction: "concerned", priority: 3, dedupeKey: `done:${e.runId}`, dedupeMs: DAY, speech: "no_results" });
    case "search.failed":
    case "search.interrupted":
      return mk(e, { reaction: "sad", priority: 3, dedupeKey: `ended:${e.runId}`, dedupeMs: DAY, speech: "no_results" });
    case "results.sorted":
      return mk(e, { reaction: "thinking", priority: 4, dedupeKey: `sort:${e.by}`, cooldownKey: "sort", cooldownMs: 15_000,
        speech: null });
    case "results.compared":
      return mk(e, { reaction: "thinking", priority: 4, dedupeKey: "compare", cooldownKey: "compare", cooldownMs: MIN,
        speech: "route_comparison" });
    case "option.opened":
      return e.risk === "RISKY"
        ? mk(e, { reaction: "concerned", priority: 3, dedupeKey: `option:${e.optionId}`, dedupeMs: MIN,
            speech: "risky_connection", target: "transfer" })
        : mk(e, { reaction: "curious", priority: 4, dedupeKey: `option:${e.optionId}`, dedupeMs: MIN, speech: "route_selected" });
    case "option.details_opened":
      return mk(e, { reaction: e.mode === "FLIGHT" ? "curious" : "pointing", priority: 4, dedupeKey: `details:${e.mode}`,
        cooldownKey: "details", cooldownMs: 10_000, speech: null, target: "leg-details" });
    case "option.last_mile_opened":
      return mk(e, { reaction: "confident", priority: 4, dedupeKey: "last-mile", cooldownKey: "last-mile",
        cooldownMs: 30_000, speech: null, target: "last-mile" });
    case "booking.started":
      return mk(e, { reaction: "confident", priority: 3, scope: "journey", journeyId: e.journeyId,
        dedupeKey: `book-start:${e.journeyId}`, dedupeMs: 30_000, speech: "booking_progress" });
    case "booking.leg_confirmed":
      return mk(e, { reaction: "happy", priority: 1, scope: "journey", journeyId: e.journeyId,
        dedupeKey: `confirmed:${e.legId}`, dedupeMs: DAY, speech: "booking_success" });
    case "booking.all_confirmed":
      return mk(e, { reaction: "celebrating", priority: 1, scope: "journey", journeyId: e.journeyId,
        dedupeKey: `all-confirmed:${e.journeyId}`, dedupeMs: DAY, speech: "journey_confirmed" });
    case "booking.failed":
      return mk(e, { reaction: "sad", priority: 0, scope: "journey", journeyId: e.journeyId,
        dedupeKey: `failed:${e.legId}`, dedupeMs: DAY, speech: "booking_failure", cancels: ["celebrating", "happy"] });
    case "recovery.opened":
      return mk(e, { reaction: "concerned", priority: 0, scope: "journey", journeyId: e.journeyId,
        dedupeKey: `recovery:${e.caseId}`, dedupeMs: DAY, speech: "recovery", cancels: ["celebrating", "happy"] });
    case "recovery.option_chosen":
      return mk(e, { reaction: "confident", priority: 3, scope: "journey", journeyId: e.journeyId,
        dedupeKey: `chosen:${e.caseId}`, dedupeMs: DAY, speech: null });
    case "recovery.resolved":
      return mk(e, { reaction: "happy", priority: 1, scope: "journey", journeyId: e.journeyId,
        dedupeKey: `resolved:${e.caseId}`, dedupeMs: DAY, speech: null });
    case "journey.upcoming":
      return mk(e, { reaction: "confident", priority: 3, scope: "journey", journeyId: e.journeyId,
        dedupeKey: `upcoming:${e.journeyId}`, dedupeMs: DAY, speech: null });
    case "journey.completed":
      return mk(e, { reaction: "farewell", priority: 1, scope: "journey", journeyId: e.journeyId,
        dedupeKey: `completed:${e.journeyId}`, dedupeMs: DAY, speech: "journey_completed" });
    case "app.awake":
      return mk(e, { reaction: "greeting", priority: 3, dedupeKey: "awake", dedupeMs: DAY, speech: "welcome", scope: "global" });
    case "user.poked":
      return mk(e, { reaction: "happy", priority: 2, dedupeKey: "poke", dedupeMs: 300, cooldownKey: "poke", cooldownMs: 1_500,
        speech: "home" });
    case "user.returned":
      return e.awayMs >= 30 * MIN
        ? mk(e, { reaction: "greeting", priority: 3, dedupeKey: "returned", dedupeMs: 10 * MIN, speech: "home" })
        : null;
    case "mode.switched":
      return mk(e, { reaction: "confident", priority: 4, dedupeKey: `mode:${e.demo}`, speech: null, scope: "global" });
    case "ambient.idle":
      return mk(e, { reaction: e.kind, priority: 5, dedupeKey: `ambient:${e.kind}`, dedupeMs: 0, speech: null });
  }
}
