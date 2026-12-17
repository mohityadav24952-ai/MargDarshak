"use client";
import { X } from "@phosphor-icons/react";
/** Policy Q&A grounded in curated documents with citations (§3.7). Never answers fares or availability. */
import { useState } from "react";
import { Button, Dialog, DialogTrigger, Heading, Modal, ModalOverlay } from "react-aria-components";
import { usePolicyQuestion } from "@/lib/api/hooks/chat";
import { ChatComposer } from "./ChatComposer";
import { Citation } from "./Citation";
import { ErrorState } from "@/components/ui/ErrorState";

export function PolicyAssistantDrawer() {
  const q = usePolicyQuestion();
  const [question, setQuestion] = useState("");
  return (
    <DialogTrigger>
      <Button className="nav-link" aria-label="Help: refunds, cancellations and rules">Help</Button>
      <ModalOverlay isDismissable className="modal-overlay drawer-overlay">
        <Modal className="drawer">
          <Dialog className="grid gap-3 outline-none">
            {({ close }) => (
              <>
                <div className="flex items-center justify-between">
                  <Heading slot="title" className="summary-title">Refunds, cancellations and rules</Heading>
                  <Button onPress={close} aria-label="Close policy help" className="btn btn-quiet icon-btn"><X aria-hidden size={18} /></Button>
                </div>
                <p className="text-sm text-ink-muted">Answers come only from the policy documents listed under each answer. Always verify with the operator.</p>
                <ChatComposer busy={q.isPending} placeholder="e.g. 3AC ticket 10 ghante pehle cancel karu to kitna refund?"
                  onSend={(t) => { setQuestion(t); q.mutate(t); }} />
                {q.isPending && <p role="status" className="text-sm">Looking it up…</p>}
                {q.isError && <ErrorState error={q.error} />}
                {q.data && (
                  <div aria-live="polite" className="grid gap-2">
                    <p className="text-sm text-ink-muted">Q: {question}</p>
                    <p>{q.data.answer}</p>
                    {q.data.mode === "passages_only" && <p className="text-xs text-ink-muted">AI summary unavailable; showing the passages directly.</p>}
                    <ul className="grid gap-1">{q.data.citations.map((c, i) => <Citation key={c.id} c={c} n={i + 1} />)}</ul>
                  </div>
                )}
              </>
            )}
          </Dialog>
        </Modal>
      </ModalOverlay>
    </DialogTrigger>
  );
}
