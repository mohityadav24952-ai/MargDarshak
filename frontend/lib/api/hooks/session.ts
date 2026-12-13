"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, unwrap } from "../client";
import { useAppStore } from "../../store";
import { supabaseAccessToken, supabaseEnabled } from "../../supabase";

/** Ensures a session exists (Supabase anonymous JWT when configured, else X-Session-Token). */
export async function bootstrapSession(): Promise<void> {
  const st = useAppStore.getState();
  if (st.authKind === "supabase" || st.sessionToken) return;
  if (supabaseEnabled()) {
    const jwt = await supabaseAccessToken();
    if (jwt) {
      const res = await unwrap(api.POST("/api/v1/sessions", { headers: { Authorization: `Bearer ${jwt}` } }));
      st.setSession(null, "supabase", res.demo_mode);
      return;
    }
  }
  const res = await unwrap(api.POST("/api/v1/sessions"));
  st.setSession(res.token ?? null, "token", res.demo_mode);
}

export function useSessionMe(enabled: boolean) {
  return useQuery({
    queryKey: ["session"],
    enabled,
    queryFn: async () => {
      const me = await unwrap(api.GET("/api/v1/sessions/me"));
      useAppStore.getState().setDemoMode(me.demo_mode); // server value wins
      return me;
    },
    staleTime: 60_000,
  });
}

export function useSwitchMode() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (demo: boolean) => unwrap(api.PATCH("/api/v1/sessions/me", { body: { demo_mode: demo } })),
    onSuccess: (me) => {
      useAppStore.getState().setDemoMode(me.demo_mode);
      qc.setQueryData(["session"], me);
    },
  });
}
