"use client";
import { useQueries, useQuery } from "@tanstack/react-query";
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

export type LocationPoint = { id: string; name: string; lat: number; lon: number };

/** Coordinates for a set of location ids (cached for the session; stops on a route rarely change). */
export function useLocationPoints(ids: string[]) {
  const unique = [...new Set(ids.filter(Boolean))].sort();
  return useQueries({
    queries: unique.map((id) => ({
      queryKey: ["location", id],
      queryFn: () => unwrap(api.GET("/api/v1/locations/{location_id}", { params: { path: { location_id: id } } })),
      staleTime: Infinity,
      retry: 0,
    })),
    combine: (results) => {
      const map: Record<string, LocationPoint> = {};
      results.forEach((r) => {
        const d = r.data;
        if (d && d.lat != null && d.lon != null) map[d.id] = { id: d.id, name: d.city_name ?? d.name, lat: d.lat, lon: d.lon };
      });
      return { points: map, loading: results.some((r) => r.isLoading) };
    },
  });
}
