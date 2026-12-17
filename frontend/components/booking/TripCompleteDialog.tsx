"use client";
/** Arrival dialog (D-031). Opens once per journey, automatically:
 * - Demo journey: when the trip preview's simulated clock passes the last leg's arrival (Simulation badge).
 * - Live journey: when every active transport leg is confirmed and its scheduled arrival has passed.
 * The summary comes only from the journey: its first and last stops, the number of legs, and the fare: the
 * booked amounts when every leg has one, otherwise the planned fare range. Nothing is invented. The "shown
 * once" mark is the journey id in this browser's localStorage (no personal data). */
import { FlagCheckered, X } from "@phosphor-icons/react";
import { Button, Dialog, Heading, Modal, ModalOverlay } from "react-aria-components";
import type { JourneyOut } from "@/lib/api/types";
import { ProvenanceBadge } from "@/components/provenance/ProvenanceBadge";
import { ModeTag } from "@/components/ui/ModeTag";
import { placeName, rupees } from "@/lib/format";

const SEEN_KEY = (journeyId: string) => `md.tripComplete.${journeyId}`;

export function arrivalShown(journeyId: string): boolean {
  try {
    return localStorage.getItem(SEEN_KEY(journeyId)) === "1";
  } catch {
    return false;
  }
}

export function markArrivalShown(journeyId: string): void {
  try {
    localStorage.setItem(SEEN_KEY(journeyId), "1");
  } catch {
    /* private mode: the dialog may show again on a later visit, which is harmless */
  }
}

/** True when a Live journey is over: every active transport leg confirmed and past its scheduled arrival. */
export function liveTripComplete(j: JourneyOut, now: number): boolean {
  if (j.is_demo) return false;
  const legs = j.legs.filter((l) => l.is_active && l.kind !== "stay");
  if (legs.length === 0 || legs.some((l) => l.status !== "CONFIRMED" || !l.arrive_at)) return false;
  return now >= Math.max(...legs.map((l) => Date.parse(l.arrive_at!)));
}

function fareText(j: JourneyOut): string {
  const legs = j.legs.filter((l) => l.is_active);
  const paid = legs.map((l) => l.active_booking?.amount_minor);
  if (legs.length > 0 && paid.every((a) => typeof a === "number")) {
    return `${rupees(paid.reduce<number>((s, a) => s + (a as number), 0))} booked`;
  }
  if (legs.some((l) => l.price_min_minor == null)) return "Not known for every leg";
  const lo = legs.reduce((s, l) => s + (l.price_min_minor ?? 0), 0);
  const hi = legs.reduce((s, l) => s + (l.price_max_minor ?? l.price_min_minor ?? 0), 0);
  return lo === hi ? `${rupees(lo)} as planned` : `${rupees(lo)}–${rupees(hi)} as planned`;
}

export function TripCompleteDialog({
  j,
  simulated,
  onClose,
  onPlanReturn,
  returnPending = false,
}: {
  j: JourneyOut;
  simulated: boolean;
  onClose: () => void;
  onPlanReturn?: () => void;
  returnPending?: boolean;
}) {
  const travel = j.legs.filter((l) => l.is_active && l.kind !== "stay").sort((a, b) => a.seq - b.seq);
  const first = travel[0];
  const last = travel[travel.length - 1];
  const origin = placeName(first?.from_city ?? j.origin_id ?? "");
  const dest = placeName(last?.to_city ?? j.destination_id ?? "");

  return (
    <ModalOverlay isOpen onOpenChange={(o) => !o && onClose()} isDismissable className="modal-overlay">
      <Modal className="modal arrival-modal" data-sim={simulated || undefined}>
        <Dialog className="arrival grid gap-4 outline-none">
          <div className="flex items-start justify-between gap-3">
            <span className="arrival-mark" aria-hidden><FlagCheckered size={22} weight="fill" /></span>
            <Button className="btn btn-quiet arrival-close" onPress={onClose} aria-label="Close">
              <X aria-hidden size={18} weight="bold" />
            </Button>
          </div>
          <div className="grid gap-2">
            <Heading slot="title" className="arrival-title">Welcome to {dest}!</Heading>
            <p className="flex flex-wrap items-center gap-2 text-sm text-ink-muted">
              {simulated ? <ProvenanceBadge tag={{ label: "SIMULATED", note: "Demo trip preview: no real travel happened" }} /> : <ModeTag isDemo={j.is_demo} />}
              <span>{simulated ? "End of the simulated trip" : "Your trip is complete, by schedule"}</span>
            </p>
          </div>
          <dl className="arrival-facts">
            <div><dt>Route</dt><dd>{origin} → {dest}</dd></div>
            <div><dt>Legs</dt><dd className="mono">{travel.length}</dd></div>
            <div><dt>Fare</dt><dd className="mono">{fareText(j)}</dd></div>
          </dl>
          <p className="arrival-line"><span className="arrival-line-who">Rahii</span> You made it to {dest}. Rest well, and tell me when you want to head back.</p>
          <div className="flex flex-wrap justify-end gap-2">
            <Button className="btn btn-secondary" onPress={onClose}>Close</Button>
            {onPlanReturn && (
              <Button className="btn btn-primary" onPress={onPlanReturn} isDisabled={returnPending}>
                {returnPending ? "Starting…" : "Plan the return trip"}
              </Button>
            )}
          </div>
        </Dialog>
      </Modal>
    </ModalOverlay>
  );
}
