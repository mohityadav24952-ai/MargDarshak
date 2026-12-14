"use client";
/** Recovery board: what happened, deterministic options, recommendation, approval when bookings change. */
import { MascotDialogue } from "@/components/content/MascotDialogue";
import { contextFor } from "@/lib/content/selector";
import { useRahiiState } from "@/components/rahii/useRahiiState";
import { use, useState } from "react";
import Link from "next/link";
import { useChooseRecovery, useRecovery } from "@/lib/api/hooks/journeys";
import { RecoveryOptionCard } from "@/components/recovery/RecoveryOptionCard";
import { ApprovalDialog } from "@/components/booking/ApprovalDialog";
import { ErrorState } from "@/components/ui/ErrorState";
import { EmptyState } from "@/components/ui/EmptyState";
import { Skeleton } from "@/components/ui/Skeleton";
import { ModeTag } from "@/components/ui/ModeTag";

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
  const rahii = useRahiiState({ loading: q.isLoading, error: q.isError, recoveryStatus: q.data?.status });
  if (q.isLoading) return <Skeleton className="h-64" />;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const c = q.data!;
  type Opt = Parameters<typeof RecoveryOptionCard>[0]["o"];
  return (
    <section aria-labelledby="h1" className="grid gap-4">
      <Link href={`/journeys/${c.journey_id}`} className="text-sm underline">Back to journey</Link>
      <header className="flex flex-wrap items-center gap-3">
        <h1 id="h1" className="text-xl font-semibold">Recovery</h1>
        <ModeTag isDemo={c.is_demo} />
        <span aria-live="polite" className="text-sm">{STATUS[c.status] ?? c.status}</span>
      </header>
      {/* Encouraging line while recovery is open; silent once resolved or closed. */}
      <MascotDialogue context={c.status === "RESOLVED" || c.status === "ABANDONED" ? null : contextFor({ recoveryStatus: c.status })}
        baseState={rahii} size={72} side="right" />
      {c.explanation && <p className="rounded-[var(--radius-md)] bg-surface-2 p-3">{c.explanation}</p>}
      {c.status === "AWAITING_APPROVAL" && c.approval_id && (
        <button className="justify-self-start underline" onClick={() => setApprovalId(c.approval_id!)}>Review the approval</button>
      )}
      {(c.status === "EXECUTING" || c.status === "RESOLVED") && (
        <p role="status">{c.status === "RESOLVED" ? "Done. Your journey is updated." : "Working on it; the journey page shows each step."}</p>
      )}
      {choose.isError && <ErrorState error={choose.error} onRetry={() => q.refetch()} />}
      {c.status === "OPTIONS_READY" && c.options.length === 0 && (
        <EmptyState title="No alternative found">Nothing was invented. You can keep the confirmed legs and retry later, or cancel from the journey page.</EmptyState>
      )}
      {c.status === "OPTIONS_READY" && (
        <ol className="grid gap-3" aria-label="Recovery options">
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
      )}
      {approvalId && <ApprovalDialog approvalId={approvalId} journeyId={c.journey_id} onClose={() => { setApprovalId(null); q.refetch(); }} />}
    </section>
  );
}
