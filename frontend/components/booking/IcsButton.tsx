"use client";
/** Downloads the .ics through the API client (it carries the session token; a plain link would not). */
import { useState } from "react";
import { Button } from "react-aria-components";
import { api } from "@/lib/api/client";

export function IcsButton({ journeyId }: { journeyId: string }) {
  const [state, setState] = useState<"idle" | "busy" | "error">("idle");
  async function download() {
    setState("busy");
    const { data, response } = await api.GET("/api/v1/journeys/{journey_id}/itinerary", {
      params: { path: { journey_id: journeyId }, query: { format: "ics" } },
      parseAs: "blob",
    });
    if (!response.ok || !data) return setState("error");
    const url = URL.createObjectURL(data as Blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `margdarshak-${journeyId}.ics`;
    a.click();
    URL.revokeObjectURL(url);
    setState("idle");
  }
  return (
    <>
      <Button onPress={download} isDisabled={state === "busy"} className="rounded-[var(--radius-sm)] border border-line px-3 py-2">
        {state === "busy" ? "Preparing…" : "Download calendar (.ics)"}
      </Button>
      {state === "error" && <span role="alert" className="text-sm text-danger">Could not download the calendar; try again.</span>}
    </>
  );
}
