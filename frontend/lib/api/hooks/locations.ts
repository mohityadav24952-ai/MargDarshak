"use client";
import { useQuery } from "@tanstack/react-query";
import { api, unwrap } from "../client";
import type { components } from "../schema";

export type LocationSuggestion = components["schemas"]["LocationSuggestion"];
type Kind = LocationSuggestion["kind"];

export function useLocationSearch(q: string, kinds?: Kind[]) {
  const trimmed = q.trim();
  return useQuery({
    queryKey: ["locations", trimmed, kinds],
    enabled: trimmed.length >= 1,
    queryFn: async () =>
      (await unwrap(api.GET("/api/v1/locations/search", { params: { query: { q: trimmed, kinds, limit: 8 } } }))).items,
    staleTime: 5 * 60_000,
  });
}
