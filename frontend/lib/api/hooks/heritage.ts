"use client";
import { useQuery } from "@tanstack/react-query";
import { api, unwrap } from "../client";
import type { components } from "../schema";
import { useAppStore } from "../../store";

export type HeritageBackdrop = components["schemas"]["HeritageBackdrop"];

/** One random variant per tab, so different sessions open on different monuments. */
function variant(): number {
  try {
    const v = sessionStorage.getItem("md.backdrop.variant");
    if (v) return Number(v);
    const n = Math.floor(Math.random() * 997);
    sessionStorage.setItem("md.backdrop.variant", String(n));
    return n;
  } catch { return Math.floor(Math.random() * 997); }
}

/** Journey-related heritage photos (STATIC). Keyed on origin + destination only: changing the date or the
 * party size never swaps the monument. History is read once per journey so marking a photo seen does not
 * refetch and replace it while it is on screen. Backdrops are decoration: failures stay quiet. */
export function useHeritageBackdrops(destinationId: string | null, originId?: string | null) {
  return useQuery({
    queryKey: ["heritage", destinationId, originId ?? null],
    enabled: Boolean(destinationId),
    queryFn: async () => {
      const { backdropSeen, backdropSitesSeen } = useAppStore.getState();
      return unwrap(
        api.GET("/api/v1/heritage/backdrops", {
          params: {
            query: {
              destination_id: destinationId!,
              origin_id: originId ?? undefined,
              variant: variant(),
              seen: backdropSeen.slice(0, 20),
              seen_sites: backdropSitesSeen.slice(0, 20),
              limit: 3,
            },
          },
        }),
      );
    },
    staleTime: Infinity,
    gcTime: 60 * 60_000,
    retry: 0,
  });
}
