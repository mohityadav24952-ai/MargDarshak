"use client";
/** Maps real app state to a Rahii state (DESIGN.md §9: Rahii mirrors real state, never invents it). */
import type { RahiiState } from "./poses";

export type RahiiInputs = {
  waking?: boolean;
  llmAvailable?: boolean;
  loading?: boolean;
  error?: boolean;
  searchStatus?: string | null; // running | completed | failed
  resultCount?: number;
  journeyStatus?: string | null; // PLANNED | BOOKING | CONFIRMED | RECOVERY_NEEDED | ...
  recoveryStatus?: string | null; // OPEN | EXECUTING | RESOLVED ...
  needsInput?: boolean;
  typing?: boolean;
};

export function rahiiStateFor(i: RahiiInputs): RahiiState {
  if (i.waking) return "waking";
  if (i.error) return "confused";
  if (i.recoveryStatus === "RESOLVED") return "relieved";
  if (i.recoveryStatus === "EXECUTING") return "working";
  if (i.recoveryStatus) return "concerned";
  if (i.journeyStatus) {
    if (["RECOVERY_NEEDED", "DISRUPTED", "PARTIALLY_FAILED", "FAILED"].includes(i.journeyStatus)) return "concerned";
    if (["CONFIRMED", "COMPLETED"].includes(i.journeyStatus)) return "celebrating";
    if (["BOOKING", "CANCELLING", "IN_RECOVERY"].includes(i.journeyStatus)) return "working";
  }
  if (i.searchStatus === "running" || i.loading) return "thinking";
  if (i.searchStatus === "failed" || i.searchStatus === "interrupted") return "concerned";
  if (i.searchStatus === "completed" || i.searchStatus === "done") return (i.resultCount ?? 0) > 0 ? "found" : "confused";
  if (i.typing) return "listening";
  if (i.needsInput) return "explaining";
  if (i.llmAvailable === false) return "resting";
  return "idle";
}

export function useRahiiState(i: RahiiInputs): RahiiState {
  return rahiiStateFor(i);
}
