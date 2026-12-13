"use client";
import { useAppStore } from "@/lib/store";
import { ModeSwitchDialog } from "./ModeSwitchDialog";

/** Persistent, non-dismissable while Demo Mode is on (§11.1, DESIGN §7). */
export function DemoBanner() {
  const demo = useAppStore((s) => s.demoMode);
  return (
    <div
      role="region"
      aria-label={demo ? "Demo Mode notice" : "Live Mode notice"}
      className={`sticky top-0 z-40 flex min-h-10 items-center gap-3 border-b border-line px-4 text-sm ${demo ? "bg-sim-tint" : "bg-surface"}`}
    >
      {demo ? (
        <>
          <span aria-hidden className="sim-hatch h-6 w-3 shrink-0 rounded-sm border border-sim" />
          <span className="flex-1">
            <strong>Demo Mode:</strong> some buses, hotel rooms and all bookings here are simulated. No real tickets are issued.
          </span>
        </>
      ) : (
        <span className="flex-1">
          <strong>Live Mode:</strong> real, cached, estimated and book-on-site data only.
        </span>
      )}
      <ModeSwitchDialog />
    </div>
  );
}
