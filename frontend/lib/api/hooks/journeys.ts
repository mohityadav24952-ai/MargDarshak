"use client";
/** Journeys, booking, approvals, recovery, hotels, notifications, demo (§9.2). Every mutation sends an
 * Idempotency-Key (client middleware). Journey reads poll while a Saga is running. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, unwrap } from "../client";
import type { FaultIn, HotelChoice, JourneyOut } from "../types";

const jKey = (id: string) => ["journey", id];

export function useJourneys() {
  return useQuery({ queryKey: ["journeys"], queryFn: () => unwrap(api.GET("/api/v1/journeys")) });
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

export function useJourneyEvents(id: string) {
  return useQuery({
    queryKey: ["journey-events", id],
    queryFn: () => unwrap(api.GET("/api/v1/journeys/{journey_id}/events", { params: { path: { journey_id: id }, query: { after: 0 } } })),
    refetchInterval: 4000,
  });
}

export function useCreateJourney() {
  return useMutation({
    mutationFn: (body: { option_id: string; hotel?: HotelChoice | null }) => unwrap(api.POST("/api/v1/journeys", { body })),
  });
}

function useJourneyMutation<TArgs>(id: string, fn: (args: TArgs) => Promise<unknown>) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSettled: () => {
      qc.invalidateQueries({ queryKey: jKey(id) });
      qc.invalidateQueries({ queryKey: ["journey-events", id] });
      qc.invalidateQueries({ queryKey: ["notifications"] });
    },
  });
}

export function useSaveTravellers(id: string) {
  return useJourneyMutation(id, (travellers: { full_name: string; age?: number | null; traveller_type?: "adult" | "child" | "infant" }[]) =>
    unwrap(api.PUT("/api/v1/journeys/{journey_id}/travellers", { params: { path: { journey_id: id } }, body: { travellers: travellers.map((t) => ({ ...t, traveller_type: t.traveller_type ?? "adult" })) } })),
  );
}

export function useBookLeg(id: string) {
  return useJourneyMutation(id, (legId: string) =>
    unwrap(api.POST("/api/v1/journeys/{journey_id}/legs/{leg_id}/book", { params: { path: { journey_id: id, leg_id: legId } } })),
  );
}

export function useBookAll(id: string) {
  return useJourneyMutation(id, () => unwrap(api.POST("/api/v1/journeys/{journey_id}/book-all", { params: { path: { journey_id: id } } })));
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
      return s === "EXECUTING" ? 2000 : false;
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
