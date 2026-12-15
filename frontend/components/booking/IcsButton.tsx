"use client";
/** Downloads the .ics through the API client (it carries the session token; a plain link would not). */
import { useState, type ReactNode } from "react";
import { Button } from "react-aria-components";
import { api } from "@/lib/api/client";

export function IcsButton({ journeyId, icon }: { journeyId: string; icon?: ReactNode }) {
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
      <Button onPress={download} isDisabled={state === "busy"} className="btn btn-secondary justify-center">
        {icon}{state === "busy" ? "Preparing…" : "Add to calendar (.ics)"}
      </Button>
      {state === "error" && <span role="alert" className="text-sm text-danger">The calendar file could not be prepared. Try again in a moment.</span>}
    </>
  );
}
