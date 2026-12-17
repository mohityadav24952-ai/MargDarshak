"use client";
import { useEffect, useState } from "react";
import { CaretDown, Flask, Broadcast } from "@phosphor-icons/react";
import { useAppStore } from "@/lib/store";
import { ModeSwitchDialog } from "./ModeSwitchDialog";

/** Always present (§11.1, DESIGN §7). D-037: a slim strip whose details can be folded away; the folded strip still
 * says "Demo Mode: simulated bookings, no real tickets", so the disclosure is never hidden. */
export function DemoBanner() {
  const demo = useAppStore((s) => s.demoMode);
  const [open, setOpen] = useState(true);
  useEffect(() => { try { setOpen(sessionStorage.getItem("md.banner") !== "folded"); } catch { /* keep open */ } }, []);
  const toggle = () => { const next = !open; setOpen(next); try { sessionStorage.setItem("md.banner", next ? "open" : "folded"); } catch { /* ignore */ } };
  return (
    <div role="region" aria-label={demo ? "Demo Mode notice" : "Live Mode notice"} className={`mode-strip ${demo ? "is-demo" : "is-live"}`} data-open={open}>
      <span aria-hidden className={demo ? "mode-strip-mark sim-hatch" : "mode-strip-mark"}>{demo ? <Flask size={13} weight="bold" /> : <Broadcast size={13} weight="bold" />}</span>
      {demo ? (
        <span className="mode-strip-text">
          <strong>Demo Mode:</strong> {open ? "some buses, hotel rooms and all bookings here are simulated. No real tickets are issued." : "simulated bookings, no real tickets."}
        </span>
      ) : (
        <span className="mode-strip-text"><strong>Live Mode:</strong> {open ? "real, cached, estimated and book-on-site data only." : "real data only."}</span>
      )}
      <button type="button" className="mode-strip-fold" aria-expanded={open} onClick={toggle}>
        <span className="sr-only">{open ? "Shorten the notice" : "Show the full notice"}</span>
        <CaretDown aria-hidden size={14} weight="bold" />
      </button>
      <ModeSwitchDialog />
    </div>
  );
}
