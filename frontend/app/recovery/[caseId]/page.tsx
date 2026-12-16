"use client";
/** Recovery (cinematic stage 9, D-023): a calm account of what happened (the case's trigger event), the options
 * the backend generated, its recommendation, and an explicit approval before confirmed bookings change.
 * RECOVERING stays the journey status while the case is open (D-022). The companion reassures; it never jokes. */
import { use, useState } from "react";
import Link from "next/link";
import { ArrowLeft, Lifebuoy } from "@phosphor-icons/react";
import { Rahii } from "@/components/rahii/Rahii";
import { useRecoveryBridge } from "@/components/rahii/bridges";
import { useChooseRecovery, useRecovery } from "@/lib/api/hooks/journeys";
import { RecoveryOptionCard } from "@/components/recovery/RecoveryOptionCard";
import { ApprovalDialog } from "@/components/booking/ApprovalDialog";
import { ErrorState } from "@/components/ui/ErrorState";
import { EmptyState } from "@/components/ui/EmptyState";
import { Skeleton } from "@/components/ui/Skeleton";
import { ModeTag } from "@/components/ui/ModeTag";
import { dayDate, time } from "@/lib/format";
import { useBusyNotice } from "@/lib/busy";

const STATUS: Record<string, string> = {
  OPEN: "Looking for alternatives…",
  OPTIONS_READY: "Choose how to continue",
  AWAITING_APPROVAL: "Waiting for your approval",
  EXECUTING: "Applying your choice…",
  RESOLVED: "Resolved",
  ABANDONED: "Closed",
};

export default function RecoveryPage({ params }: { params: Promise<{ caseId: string }> }) {
  const { caseId } = use(params);
  const q = useRecovery(caseId);
  const choose = useChooseRecovery(caseId);
  const [approvalId, setApprovalId] = useState<string | null>(null);
  useRecoveryBridge(q.data);
  const rs = q.data?.status;
  useBusyNotice(`recovery-${caseId}`, rs === "OPEN" ? {
    kind: "recovery",
    title: "Finding other ways to continue",
    body: "Looking for alternatives for the affected part of your trip. Nothing changes until you choose.",
    demo: q.data?.is_demo,
  } : rs === "EXECUTING" || choose.isPending ? {
    kind: "recovery",
    title: "Applying your choice",
    body: "Updating your trip with the option you picked. Progress is saved, so leaving this page loses nothing.",
    demo: q.data?.is_demo,
  } : null);
  if (q.isLoading) return <div className="grid gap-4" aria-busy="true"><Skeleton className="h-28" /><Skeleton className="h-64" /></div>;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const c = q.data!;
  type Opt = Parameters<typeof RecoveryOptionCard>[0]["o"];
  const trig = (c.trigger ?? null) as { type?: string; leg_seq?: number | null; reason?: string | null; at?: string } | null;
  const closed = c.status === "RESOLVED" || c.status === "ABANDONED";
  const what = trig
    ? `${trig.type === "DISRUPTED" ? "The operator disrupted" : "We could not book"} ${trig.leg_seq ? `leg ${trig.leg_seq}` : "a leg"}${trig.reason ? ` (${trig.reason})` : ""}${trig.at ? `, at ${time(trig.at)} on ${dayDate(trig.at)}` : ""}.`
    : "Part of this journey needs attention.";

  return (
    <section aria-labelledby="h1" className="journey-page">
      <Link href={`/journeys/${c.journey_id}`} className="back-link"><ArrowLeft aria-hidden size={16} /> Back to the journey</Link>
      <header className="journey-head">
        <div className="min-w-0 grid gap-2">
          <h1 id="h1" className="option-title">Let&rsquo;s get you there another way</h1>
          <p className="option-meta">
            <span aria-live="polite">{STATUS[c.status] ?? c.status}</span>
            <ModeTag isDemo={c.is_demo} />
          </p>
        </div>
        {/* Encouraging line while recovery is open; silent once resolved or closed. */}
        <Rahii size={72} side="left" context={closed ? null : "recovery"} contextKey={c.status}
          facts={{ recoveryStatus: c.status, critical: true }} />
      </header>

      <div className="callout" data-tone={closed ? undefined : "bad"}>
        <Lifebuoy aria-hidden size={22} />
        <div className="min-w-0 grid gap-1">
          <p className="font-medium">What happened</p>
          <p className="text-sm text-ink-muted">{what} Your other bookings are unchanged until you choose.</p>
        </div>
      </div>

      {c.explanation && <p className="results-explain">{c.explanation}</p>}
      {c.status === "AWAITING_APPROVAL" && c.approval_id && (
        <div className="callout" data-tone="warn">
          <Lifebuoy aria-hidden size={22} />
          <p className="min-w-0">Your choice needs approval because it changes confirmed bookings.</p>
          <button type="button" className="btn btn-primary" onClick={() => setApprovalId(c.approval_id!)}>Review the approval</button>
        </div>
      )}
      {c.status === "OPEN" && <Skeleton className="h-40" />}
      {(c.status === "EXECUTING" || closed) && (
        <p role="status" className="panel-note">
          {c.status === "RESOLVED" ? "Done. Your journey is updated; its page shows every step."
            : c.status === "ABANDONED" ? "This recovery case is closed. The journey page shows the current state."
            : "Working on it. The journey page shows each step as it happens."}{" "}
          <Link className="underline" href={`/journeys/${c.journey_id}`}>Open the journey</Link>
        </p>
      )}
      {choose.isError && <ErrorState error={choose.error} onRetry={() => q.refetch()} />}
      {c.status === "OPTIONS_READY" && c.options.length === 0 && (
        <EmptyState title="No alternative found">
          Nothing was invented to fill the gap. You can keep the confirmed legs and check again later, or cancel from the journey page.
        </EmptyState>
      )}
      {c.status === "OPTIONS_READY" && c.options.length > 0 && (
        <section aria-labelledby="opts-h" className="grid gap-3">
          <h2 id="opts-h" className="step-h">Your options</h2>
          {c.options_generated_at && <p className="text-sm text-ink-muted">Prepared at {time(c.options_generated_at)} on {dayDate(c.options_generated_at)}.</p>}
          <ol className="results-list" aria-label="Recovery options">
            {(c.options as Opt[]).map((o) => (
              <li key={o.id}>
                <RecoveryOptionCard
                  o={o}
                  disabled={choose.isPending}
                  onChoose={() => choose.mutate(o.id, { onSuccess: (r) => r.approval_id && setApprovalId(r.approval_id) })}
                />
              </li>
            ))}
          </ol>
        </section>
      )}
      {approvalId && <ApprovalDialog approvalId={approvalId} journeyId={c.journey_id} onClose={() => { setApprovalId(null); q.refetch(); }} />}
    </section>
  );
}
