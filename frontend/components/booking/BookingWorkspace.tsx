"use client";
/** Journey booking workspace: travellers, legs with actions, approvals, recovery link, history (§8.2). */
import { useState } from "react";
import Link from "next/link";
import { Button } from "react-aria-components";
import type { JourneyOut } from "@/lib/api/types";
import {
  useBookAll,
  useBookLeg,
  useDisrupt,
  useHandoffConfirm,
  useHandoffOpened,
  usePlanReturn,
  useRequestCancel,
} from "@/lib/api/hooks/journeys";
import { LegBookingCard } from "./LegBookingCard";
import { TravellerForm } from "./TravellerForm";
import { ApprovalDialog } from "./ApprovalDialog";
import { EventTimeline } from "./EventTimeline";
import { ErrorState } from "@/components/ui/ErrorState";
import { ModeTag } from "@/components/ui/ModeTag";
import { IcsButton } from "./IcsButton";
import { JOURNEY_STATUS } from "@/lib/status";
import { useRouter } from "next/navigation";

export function BookingWorkspace({ j }: { j: JourneyOut }) {
  const router = useRouter();
  const book = useBookLeg(j.id);
  const all = useBookAll(j.id);
  const cancel = useRequestCancel(j.id);
  const opened = useHandoffOpened(j.id);
  const confirm = useHandoffConfirm(j.id);
  const disrupt = useDisrupt(j.id);
  const ret = usePlanReturn(j.id);
  const [approvalId, setApprovalId] = useState<string | null>(null);
  const busy = j.active_saga?.status === "RUNNING";
  const err = book.error ?? all.error ?? cancel.error ?? opened.error ?? confirm.error ?? disrupt.error ?? ret.error;
  const pending = j.pending_approvals[0];
  const active = j.legs.filter((l) => l.is_active);
  const replaced = j.legs.filter((l) => !l.is_active);
  return (
    <section aria-labelledby="jh" className="grid gap-4">
      <header className="flex flex-wrap items-center gap-3">
        <h1 id="jh" className="text-xl font-semibold">{j.title}</h1>
        <ModeTag isDemo={j.is_demo} />
        <span aria-live="polite" className="rounded-[var(--radius-sm)] border border-line px-2 text-sm">{JOURNEY_STATUS[j.status] ?? j.status}</span>
        {busy && <span role="status" className="text-sm">Working on it…</span>}
      </header>
      {j.open_recovery_case_id && (
        <div role="alert" className="rounded-[var(--radius-md)] border border-danger p-3">
          <p className="font-medium">Part of this trip needs attention.</p>
          <Link className="underline" href={`/recovery/${j.open_recovery_case_id}`}>See recovery options</Link>
        </div>
      )}
      {pending && (
        <div className="rounded-[var(--radius-md)] border border-warning p-3">
          <p className="font-medium">An approval is waiting for you.</p>
          <Button className="underline" onPress={() => setApprovalId(pending.id)}>Review it</Button>
        </div>
      )}
      <TravellerForm journeyId={j.id} passengers={j.passengers} complete={j.travellers_complete} />
      <div className="flex flex-wrap gap-2">
        {j.can_book_all && (
          <Button isDisabled={!j.travellers_complete || all.isPending} onPress={() => all.mutate(undefined)}
            className="rounded-[var(--radius-sm)] bg-teal px-3 py-2 text-surface disabled:opacity-50">
            {all.isPending ? "Starting…" : j.is_demo ? "Book all remaining legs (demo)" : "Start booking all legs"}
          </Button>
        )}
        <IcsButton journeyId={j.id} />
        {!j.parent_journey_id && (
          <Button className="rounded-[var(--radius-sm)] border border-line px-3 py-2" isDisabled={ret.isPending}
            onPress={() => ret.mutate(undefined, { onSuccess: (r) => router.push(`/plan/${r.search_session_id}`) })}>
            Plan return trip
          </Button>
        )}
      </div>
      {!j.travellers_complete && <p className="text-sm text-ink-muted">Add traveller details to enable booking.</p>}
      {err && <ErrorState error={err} />}
      <div className="grid gap-3">
        {active.map((leg) => (
          <LegBookingCard
            key={leg.id}
            leg={leg}
            busy={busy || book.isPending}
            onBook={() => book.mutate(leg.id)}
            onCancel={() => cancel.mutate(leg.id, { onSuccess: (a) => setApprovalId((a as { id: string }).id) })}
            onHandoffOpened={() => opened.mutate(leg.id)}
            onHandoffConfirm={(outcome, reference) => confirm.mutate({ legId: leg.id, outcome, reference })}
            demoControls={
              j.is_demo && leg.status === "CONFIRMED" ? (
                <Button className="rounded-[var(--radius-sm)] border border-sim px-3 py-1.5 text-sim" onPress={() => disrupt.mutate(leg.id)}>
                  Disrupt this leg now (demo)
                </Button>
              ) : null
            }
          />
        ))}
      </div>
      {replaced.length > 0 && (
        <details>
          <summary className="cursor-pointer text-sm">Replaced legs ({replaced.length})</summary>
          <div className="mt-2 grid gap-2">
            {replaced.map((leg) => (
              <LegBookingCard key={leg.id} leg={leg} busy onBook={() => {}} onCancel={() => {}} onHandoffOpened={() => {}} onHandoffConfirm={() => {}} />
            ))}
          </div>
        </details>
      )}
      <section aria-labelledby="hist" className="grid gap-2">
        <h2 id="hist" className="font-semibold">History</h2>
        <EventTimeline journeyId={j.id} />
      </section>
      {approvalId && <ApprovalDialog approvalId={approvalId} journeyId={j.id} onClose={() => setApprovalId(null)} />}
    </section>
  );
}
