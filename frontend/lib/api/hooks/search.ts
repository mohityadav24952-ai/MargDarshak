"use client";
import { useMutation, useQuery } from "@tanstack/react-query";
import { api, unwrap } from "../client";
import type { RunOut, TripRequirements, TripRequirementsInput } from "../types";

/** Form path: create a search session, store requirements, start the search (§9.3). */
export function useStartSearch() {
  return useMutation({
    mutationFn: async ({ requirements, searchId }: { requirements: TripRequirementsInput; searchId?: string }) => {
      const id = searchId ?? (await unwrap(api.POST("/api/v1/planner/sessions"))).id;
      const state = await unwrap(
        api.PUT("/api/v1/planner/sessions/{ss_id}/requirements", { params: { path: { ss_id: id } }, body: requirements as TripRequirements }),
      );
      if (state.status !== "ready") return { searchId: id, state, runId: null as string | null };
      const started = await unwrap(api.POST("/api/v1/planner/sessions/{ss_id}/search", { params: { path: { ss_id: id } } }));
      return { searchId: id, state, runId: started.run_id };
    },
  });
}

export function useRetrySearch(searchId: string) {
  return useMutation({
    mutationFn: () => unwrap(api.POST("/api/v1/planner/sessions/{ss_id}/search", { params: { path: { ss_id: searchId } } })),
  });
}

export function useSearchSession(searchId: string) {
  return useQuery({
    queryKey: ["search-session", searchId],
    queryFn: () => unwrap(api.GET("/api/v1/planner/sessions/{ss_id}", { params: { path: { ss_id: searchId } } })),
  });
}

/** Polls every second while running (own resource: not rate limited). */
export function useRun(runId: string | null | undefined) {
  return useQuery({
    queryKey: ["run", runId],
    enabled: !!runId,
    queryFn: () => unwrap(api.GET("/api/v1/searches/{run_id}", { params: { path: { run_id: runId! } } })),
    // A queued run (MAX_CONCURRENT_SEARCHES busy) must keep polling too, or the page would wait forever (D-026).
    refetchInterval: (q) => {
      const r = q.state.data as RunOut | undefined;
      if (r?.status === "running" || r?.status === "queued") return 1000;
      // D-029: results arrive with a template explanation; the optional AI wording follows within seconds.
      const pending = (r?.stats as Record<string, unknown> | undefined)?.explanation_pending === true;
      const fresh = r?.finished_at ? Date.now() - new Date(r.finished_at).getTime() < 30_000 : false;
      return pending && fresh ? 2000 : false;
    },
  });
}

export function useOption(optionId: string) {
  return useQuery({
    queryKey: ["option", optionId],
    queryFn: () => unwrap(api.GET("/api/v1/options/{option_id}", { params: { path: { option_id: optionId } } })),
  });
}

export function useAlternatives(
  optionId: string,
  seq: number | null,
  filters: string,
  sort: "departure" | "duration" | "price" | "seats",
) {
  return useQuery({
    queryKey: ["alternatives", optionId, seq, filters, sort],
    enabled: seq !== null,
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/options/{option_id}/legs/{seq}/alternatives", {
          params: { path: { option_id: optionId, seq: seq! }, query: { filters: filters || undefined, sort } },
        }),
      ),
  });
}

export function useHandoffLink(optionId: string) {
  return useMutation({
    mutationFn: (seq: number) =>
      unwrap(api.POST("/api/v1/options/{option_id}/legs/{seq}/handoff-link", { params: { path: { option_id: optionId, seq } } })),
  });
}
