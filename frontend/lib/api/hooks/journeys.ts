"use client";
/** Journeys, booking, approvals, recovery, hotels, notifications, demo (§9.2). Every mutation sends an
 * Idempotency-Key (client middleware). Journey reads poll while a Saga is running. */
import { useEffect } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, unwrap } from "../client";
import type { CalendarOut, EventOut, FaultIn, FlightPositionOut, HotelChoice, JourneyOut } from "../types";

const jKey = (id: string) => ["journey", id];

export function useJourneys() {
  return useQuery({ queryKey: ["journeys"], queryFn: () => unwrap(api.GET("/api/v1/journeys")) });
}

/** D-041: warm the journey query (e.g. on hover of its card) so the page opens with data. */
export function usePrefetchJourney() {
  const qc = useQueryClient();
  return (id: string) => qc.prefetchQuery({
    queryKey: jKey(id),
    queryFn: () => unwrap(api.GET("/api/v1/journeys/{journey_id}", { params: { path: { journey_id: id } } })),
    staleTime: 15_000,
  });
}

export function useJourney(id: string) {
  return useQuery({
    queryKey: jKey(id),
    queryFn: () => unwrap(api.GET("/api/v1/journeys/{journey_id}", { params: { path: { journey_id: id } } })),
    refetchInterval: (q) => {
      const j = q.state.data as JourneyOut | undefined;
      const busy = j?.active_saga?.status === "RUNNING" || j?.legs.some((l) => l.status === "PROCESSING");
      return busy ? 1500 : 15000;
    },
  });
}

type EventsPage = { events: EventOut[]; next_after: number };
const EVENTS_PAGE = 200; // backend events_after() limit

const isBusy = (j: JourneyOut | undefined) =>
  j?.active_saga?.status === "RUNNING" || Boolean(j?.legs.some((l) => l.status === "PROCESSING" || l.status === "CANCELLING"));
const isSettled = (j: JourneyOut | undefined) =>
  (j?.status === "COMPLETED" || j?.status === "CANCELLED") && !j.active_saga && !j.open_recovery_case_id;

/** The journey's event history, fetched incrementally (perf, D-025): each poll asks only for events after the last
 * one already held (`next_after`), and appends them. Polls every 4 s while booking work runs, every 15 s otherwise,
 * and not at all once the journey is completed or cancelled with nothing pending; any change to the journey
 * (its `version`) or any mutation (invalidation) still fetches new events at once, so nothing is missed. */
export function useJourneyEvents(id: string) {
  const qc = useQueryClient();
  const key = ["journey-events", id];
  const journey = useJourney(id).data; // same query as the page: deduplicated, no extra request
  const q = useQuery({
    queryKey: key,
    queryFn: async () => {
      const held = qc.getQueryData<EventsPage>(key);
      let after = held?.next_after ?? 0;
      const events = [...(held?.events ?? [])];
      for (let i = 0; i < 20; i++) {
        const page = await unwrap(api.GET("/api/v1/journeys/{journey_id}/events", { params: { path: { journey_id: id }, query: { after } } }));
        const seen = new Set(events.map((e) => e.id));
        events.push(...page.events.filter((e) => !seen.has(e.id)));
        after = page.next_after;
        if (page.events.length < EVENTS_PAGE) break;
      }
      return { events, next_after: after } satisfies EventsPage;
    },
    refetchInterval: () => (isBusy(journey) ? 4000 : isSettled(journey) ? false : 15000),
  });
  const version = journey?.version;
  const { refetch } = q;
  useEffect(() => {
    if (version !== undefined) void refetch();
  }, [version, refetch]);
  return q;
}

export function useCreateJourney() {
  return useMutation({
    mutationFn: (body: { option_id: string; hotel?: HotelChoice | null }) => unwrap(api.POST("/api/v1/journeys", { body })),
  });
}

function invalidateJourney(qc: ReturnType<typeof useQueryClient>, id: string) {
  qc.invalidateQueries({ queryKey: jKey(id) });
  qc.invalidateQueries({ queryKey: ["journey-events", id] });
  qc.invalidateQueries({ queryKey: ["notifications"] });
}

function useJourneyMutation<TArgs>(id: string, fn: (args: TArgs) => Promise<unknown>) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSettled: () => invalidateJourney(qc, id),
  });
}

export function useSaveTravellers(id: string) {
  return useJourneyMutation(id, (travellers: { full_name: string; age?: number | null; traveller_type?: "adult" | "child" | "infant" }[]) =>
    unwrap(api.PUT("/api/v1/journeys/{journey_id}/travellers", { params: { path: { journey_id: id } }, body: { travellers: travellers.map((t) => ({ ...t, traveller_type: t.traveller_type ?? "adult" })) } })),
  );
}

/** The state a leg is in right after its book request is accepted, applied to the cached journey at once
 * (D-031). Until the refetch arrived the card kept its "Book" button, and a second click reached a leg the
 * simulator had already confirmed ("cannot be booked right now (it is confirmed)"). A handoff leg shows its
 * supplier link and reference form; any other leg shows as processing with no actions. Errors restore the
 * server's state by refetching (onSettled invalidates). */
function markBooking(j: JourneyOut, legIds: Set<string>): JourneyOut {
  return {
    ...j,
    can_book_all: false,
    legs: j.legs.map((l) =>
      !legIds.has(l.id) || !l.actions.includes("book")
        ? l
        : l.booking_mode === "HANDOFF"
          ? { ...l, status: "HANDOFF_REQUIRED", actions: ["handoff_open", "handoff_confirm"] }
          : { ...l, status: "PROCESSING", actions: [] },
    ),
  };
}

export function useBookLeg(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (legId: string) =>
      unwrap(api.POST("/api/v1/journeys/{journey_id}/legs/{leg_id}/book", { params: { path: { journey_id: id, leg_id: legId } } })),
    onMutate: async (legId: string) => {
      await qc.cancelQueries({ queryKey: jKey(id) });
      qc.setQueryData<JourneyOut>(jKey(id), (j) => (j ? markBooking(j, new Set([legId])) : j));
    },
    onSettled: () => invalidateJourney(qc, id),
  });
}

export function useBookAll(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => unwrap(api.POST("/api/v1/journeys/{journey_id}/book-all", { params: { path: { journey_id: id } } })),
    onMutate: async () => {
      await qc.cancelQueries({ queryKey: jKey(id) });
      qc.setQueryData<JourneyOut>(jKey(id), (j) =>
        j ? markBooking(j, new Set(j.legs.filter((l) => l.is_active && l.status === "NOT_STARTED").map((l) => l.id))) : j,
      );
    },
    onSettled: () => invalidateJourney(qc, id),
  });
}

export function useHandoffOpened(id: string) {
  return useJourneyMutation(id, (legId: string) =>
    unwrap(api.POST("/api/v1/journeys/{journey_id}/legs/{leg_id}/handoff/opened", { params: { path: { journey_id: id, leg_id: legId } } })),
  );
}

export function useHandoffConfirm(id: string) {
  return useJourneyMutation(id, (a: { legId: string; outcome: "booked" | "not_booked" | "cancelled"; reference?: string }) =>
    unwrap(
      api.POST("/api/v1/journeys/{journey_id}/legs/{leg_id}/handoff/confirm", {
        params: { path: { journey_id: id, leg_id: a.legId } },
        body: { outcome: a.outcome, reference: a.reference ?? null },
      }),
    ),
  );
}

export function useRequestCancel(id: string) {
  return useJourneyMutation(id, (legId: string) =>
    unwrap(api.POST("/api/v1/journeys/{journey_id}/legs/{leg_id}/cancel", { params: { path: { journey_id: id, leg_id: legId } } })),
  );
}

export function usePlanReturn(id: string) {
  return useMutation({
    mutationFn: () => unwrap(api.POST("/api/v1/journeys/{journey_id}/plan-return", { params: { path: { journey_id: id } } })),
  });
}

export function useApproval(approvalId: string | null) {
  return useQuery({
    queryKey: ["approval", approvalId],
    enabled: !!approvalId,
    queryFn: () => unwrap(api.GET("/api/v1/approvals/{approval_id}", { params: { path: { approval_id: approvalId! } } })),
  });
}

export function useDecide(journeyId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (a: { approvalId: string; decision: "approve" | "reject"; payload_hash: string }) =>
      unwrap(
        api.POST("/api/v1/approvals/{approval_id}/decision", {
          params: { path: { approval_id: a.approvalId } },
          body: { decision: a.decision, payload_hash: a.payload_hash },
        }),
      ),
    onSettled: () => {
      qc.invalidateQueries({ queryKey: jKey(journeyId) });
      qc.invalidateQueries({ queryKey: ["approval"] });
      qc.invalidateQueries({ queryKey: ["recovery"] });
    },
  });
}

export function useRecovery(caseId: string) {
  return useQuery({
    queryKey: ["recovery", caseId],
    queryFn: () => unwrap(api.GET("/api/v1/recovery/{case_id}", { params: { path: { case_id: caseId } } })),
    refetchInterval: (q) => {
      const s = (q.state.data as { status?: string } | undefined)?.status;
      // OPEN: options are still being prepared; keep polling so the page leaves its loading state (D-026).
      return s === "EXECUTING" || s === "OPEN" ? 2000 : false;
    },
  });
}

export function useChooseRecovery(caseId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (optionId: string) =>
      unwrap(api.POST("/api/v1/recovery/{case_id}/choose", { params: { path: { case_id: caseId } }, body: { option_id: optionId } })),
    onSettled: () => qc.invalidateQueries({ queryKey: ["recovery", caseId] }),
  });
}

export function useHotels(cityId: string | null, checkIn: string, checkOut: string) {
  return useQuery({
    queryKey: ["hotels", cityId, checkIn, checkOut],
    enabled: !!cityId && !!checkIn && !!checkOut,
    queryFn: () =>
      unwrap(api.GET("/api/v1/hotels/search", { params: { query: { city_id: cityId!, check_in: checkIn, check_out: checkOut } } })),
  });
}

export function useNotifications(enabled = true) {
  return useQuery({
    queryKey: ["notifications"],
    enabled,
    queryFn: () => unwrap(api.GET("/api/v1/notifications")),
    refetchInterval: 30000,
  });
}

export function useMarkRead() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => unwrap(api.POST("/api/v1/notifications/{notification_id}/read", { params: { path: { notification_id: id } } })),
    onSettled: () => qc.invalidateQueries({ queryKey: ["notifications"] }),
  });
}

export function useScenarios(enabled: boolean) {
  return useQuery({ queryKey: ["scenarios"], enabled, queryFn: () => unwrap(api.GET("/api/v1/demo/scenarios")) });
}

export function useStartScenario() {
  return useMutation({
    mutationFn: (id: string) => unwrap(api.POST("/api/v1/demo/scenarios/{scenario_id}/start", { params: { path: { scenario_id: id } } })),
  });
}

export function useArmFault(journeyId: string) {
  return useJourneyMutation(journeyId, (body: FaultIn) =>
    unwrap(api.POST("/api/v1/demo/journeys/{journey_id}/faults", { params: { path: { journey_id: journeyId } }, body })),
  );
}

export function useDisrupt(journeyId: string) {
  return useJourneyMutation(journeyId, (legId: string) =>
    unwrap(api.POST("/api/v1/demo/journeys/{journey_id}/legs/{leg_id}/disrupt", { params: { path: { journey_id: journeyId, leg_id: legId } } })),
  );
}

export function useDemoReset() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => unwrap(api.POST("/api/v1/demo/reset")),
    onSettled: () => qc.invalidateQueries({ queryKey: ["journeys"] }),
  });
}

/** Confirmed tickets as calendar events (D-027). Refetched whenever the journey version changes. */
export function useCalendar(journeyId: string, version: number) {
  return useQuery({
    queryKey: ["calendar", journeyId, version],
    queryFn: () => unwrap(api.GET("/api/v1/journeys/{journey_id}/calendar", { params: { path: { journey_id: journeyId } } })) as Promise<CalendarOut>,
  });
}

/** Live aircraft position for a flight leg (D-027): polls at the server's pace while the page is visible. */
export function useFlightPosition(journeyId: string, legId: string | null) {
  return useQuery({
    queryKey: ["flight-position", journeyId, legId],
    enabled: !!legId,
    queryFn: () =>
      unwrap(api.GET("/api/v1/journeys/{journey_id}/legs/{leg_id}/flight-position", {
        params: { path: { journey_id: journeyId, leg_id: legId! } },
      })) as Promise<FlightPositionOut>,
    refetchInterval: (q) => {
      const d = q.state.data as FlightPositionOut | undefined;
      if (!d || d.status === "unsupported") return false;
      return Math.max(30, d.next_check_s) * 1000;
    },
    refetchIntervalInBackground: false,
    retry: 0,
  });
}

/** Stays on an existing journey (D-035): stay legs, booked like any other leg. */
export type StayBody = { city_id: string; check_in: string; check_out: string; guests: number; rooms: number; hotel_id?: string | null };
export function useAddStay(id: string) {
  return useJourneyMutation(id, (body: StayBody) =>
    unwrap(api.POST("/api/v1/journeys/{journey_id}/stays", { params: { path: { journey_id: id } }, body })));
}
export function useUpdateStay(id: string) {
  return useJourneyMutation(id, ({ legId, body }: { legId: string; body: StayBody }) =>
    unwrap(api.PUT("/api/v1/journeys/{journey_id}/stays/{leg_id}", { params: { path: { journey_id: id, leg_id: legId } }, body })));
}
export function useRemoveStay(id: string) {
  return useJourneyMutation(id, (legId: string) =>
    unwrap(api.DELETE("/api/v1/journeys/{journey_id}/stays/{leg_id}", { params: { path: { journey_id: id, leg_id: legId } } })));
}

/** Live hotel prices (D-036): Google Hotels via SerpApi, cached server-side for 6 h. */
export function useHotelOffers(cityId: string | null, checkIn: string, checkOut: string, adults: number, enabled = true) {
  return useQuery({
    queryKey: ["hotel-offers", cityId, checkIn, checkOut, adults],
    enabled: enabled && !!cityId && !!checkIn && !!checkOut,
    staleTime: 10 * 60_000,
    queryFn: () =>
      unwrap(api.GET("/api/v1/hotels/offers", { params: { query: { city_id: cityId!, check_in: checkIn, check_out: checkOut, adults } } })),
  });
}
