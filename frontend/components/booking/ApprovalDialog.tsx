"use client";
/** Shows the exact action set and fees, the expiry, and approves with the payload hash (§6.6). */
import { useEffect, useState } from "react";
import { Button, Dialog, Heading, Modal, ModalOverlay } from "react-aria-components";
import { useApproval, useDecide } from "@/lib/api/hooks/journeys";
import { ErrorState } from "@/components/ui/ErrorState";
import { ProvenanceBadge } from "@/components/provenance/ProvenanceBadge";
import { rupees } from "@/lib/format";

type Any = Record<string, unknown>;
const r = (v: unknown) => (typeof v === "number" ? rupees(v) : "depends on the supplier");

function useCountdown(iso: string | undefined) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, []);
  if (!iso) return null;
  const s = Math.max(0, Math.floor((new Date(iso).getTime() - now) / 1000));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

function Summary({ kind, s }: { kind: string; s: Any }) {
  if (kind === "PRICE_INCREASE")
    return (
      <p>
        The price for leg {String(s.leg_seq)} went from {r(s.old_minor)} to {r(s.new_minor)} per person (+{String(s.pct)}%). Approve to book at the new price.
      </p>
    );
  const legs = ((kind === "CANCEL_CONFIRMED" ? s.legs : s.fee_items) as Any[] | undefined) ?? [];
  return (
    <div className="grid gap-2">
      {kind === "RECOVERY_PLAN" && <p className="font-medium">{String(s.title)}</p>}
      {legs.length > 0 && (
        <table className="data-table">
          <caption className="text-left font-medium">Cancellations</caption>
          <thead>
            <tr className="text-left text-ink-muted"><th>Leg</th><th>Paid</th><th>Fee</th><th>Refund</th></tr>
          </thead>
          <tbody>
            {legs.map((l, i) => (
              <tr key={i} className="mono">
                <td>{String(l.seq)}</td><td>{r(l.amount_minor)}</td><td>{r(l.fee_minor)}</td><td>{r(l.refund_minor)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {legs.some((l) => l.fee_note === "Simulated fee (demo)") && <ProvenanceBadge tag={{ label: "SIMULATED", note: "Simulated fees" }} />}
      {kind === "RECOVERY_PLAN" && Array.isArray(s.book) && (s.book as Any[]).length > 0 && (
        <ul className="list-disc pl-5 text-sm">
          {(s.book as Any[]).map((b, i) => (
            <li key={i}>Book leg {String(b.leg_seq)}: {String(b.service_name ?? "")} {typeof b.price_min_minor === "number" && b.price_min_minor > 0 ? `(${rupees(b.price_min_minor)})` : ""}</li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function ApprovalDialog({ approvalId, journeyId, onClose }: { approvalId: string; journeyId: string; onClose: () => void }) {
  const q = useApproval(approvalId);
  const d = useDecide(journeyId);
  const left = useCountdown(q.data?.expires_at);
  const a = q.data;
  const decide = (decision: "approve" | "reject") =>
    a && d.mutate({ approvalId: a.id, decision, payload_hash: a.payload_hash }, { onSuccess: onClose });
  return (
    <ModalOverlay isOpen onOpenChange={(o) => !o && onClose()} isDismissable className="modal-overlay">
      <Modal className="modal">
        <Dialog className="grid gap-3 outline-none">
          <Heading slot="title" className="summary-title">
            {a?.kind === "PRICE_INCREASE" ? "Approve the new price?" : a?.kind === "RECOVERY_PLAN" ? "Approve this recovery plan?" : "Cancel this booking?"}
          </Heading>
          {q.isLoading && <p>Loading…</p>}
          {q.isError && <ErrorState error={q.error} onRetry={() => q.refetch()} />}
          {a && (
            <>
              <Summary kind={a.kind} s={a.summary as Any} />
              {a.status === "PENDING" ? (
                <p className="text-sm text-ink-muted">
                  This approval expires in <span className="mono" aria-hidden>{left}</span>
                  <span className="sr-only">{a.expires_at ? `at ${new Date(a.expires_at).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit", timeZone: "Asia/Kolkata" })}` : ""}</span>. Nothing changes until you approve.
                </p>
              ) : (
                <p role="status" className="text-sm">This approval is {a.status.toLowerCase()}; nothing will change.</p>
              )}
              <p className="mono text-xs text-ink-muted break-all">Approval code {a.payload_hash.slice(0, 12)}…</p>
              {d.isError && <ErrorState error={d.error} />}
              <div className="flex justify-end gap-2">
                <Button className="btn btn-secondary" onPress={() => (a.status === "PENDING" ? decide("reject") : onClose())}>
                  {a.status === "PENDING" ? "Keep as is" : "Close"}
                </Button>
                {a.status === "PENDING" && (
                  <Button isDisabled={d.isPending} className="btn btn-primary" onPress={() => decide("approve")}>
                    {d.isPending ? "Approving…" : "Approve"}
                  </Button>
                )}
              </div>
            </>
          )}
        </Dialog>
      </Modal>
    </ModalOverlay>
  );
}
