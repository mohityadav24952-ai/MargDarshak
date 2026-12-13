"use client";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api, unwrap } from "../client";

/** One chat turn; creates the search session on first use. */
export function useChatTurn() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ searchId, text }: { searchId?: string | null; text: string }) => {
      const id = searchId ?? (await unwrap(api.POST("/api/v1/planner/sessions"))).id;
      const turn = await unwrap(
        api.POST("/api/v1/planner/sessions/{ss_id}/messages", { params: { path: { ss_id: id } }, body: { text } }),
      );
      return { searchId: id, turn };
    },
    onSuccess: ({ searchId }) => qc.invalidateQueries({ queryKey: ["search-session", searchId] }),
  });
}

export function usePolicyQuestion() {
  return useMutation({
    mutationFn: (question: string) => unwrap(api.POST("/api/v1/assist/policy", { body: { question } })),
  });
}
