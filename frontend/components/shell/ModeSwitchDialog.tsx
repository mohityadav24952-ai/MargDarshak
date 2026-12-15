"use client";
import { Button, Dialog, DialogTrigger, Heading, Modal, ModalOverlay } from "react-aria-components";
import { useSwitchMode } from "@/lib/api/hooks/session";
import { useAppStore } from "@/lib/store";
import { friendlyError } from "@/lib/api/client";

/** Explains that existing journeys keep their mode (§11.1 step 3). */
export function ModeSwitchDialog() {
  const demo = useAppStore((s) => s.demoMode);
  const m = useSwitchMode();
  const target = !demo;
  return (
    <DialogTrigger>
      <Button className="btn btn-primary">
        {demo ? "Switch to Live Mode" : "Switch to Demo Mode"}
      </Button>
      <ModalOverlay className="modal-overlay">
        <Modal className="modal">
          <Dialog className="outline-none">
            {({ close }) => (
              <>
                <Heading slot="title" className="summary-title">
                  {target ? "Switch to Demo Mode?" : "Switch to Live Mode?"}
                </Heading>
                <p className="mt-2 text-ink-muted">
                  {target
                    ? "Demo Mode adds simulated buses, hotel rooms and bookings, always labelled “Simulation”. No real tickets are issued."
                    : "Live Mode shows only real, cached, estimated and book-on-site data. Simulated inventory, prices and bookings never appear."}
                </p>
                <p className="mt-2 text-ink-muted">
                  This affects only new searches and journeys. Existing journeys and bookings keep their own mode and labels.
                </p>
                {m.error && <p role="alert" className="mt-2 text-danger">{friendlyError(m.error).title}</p>}
                <div className="mt-5 flex justify-end gap-2">
                  <Button className="btn btn-secondary" onPress={close}>Cancel</Button>
                  <Button
                    className="btn btn-primary"
                    isDisabled={m.isPending}
                    onPress={() => m.mutate(target, { onSuccess: close })}
                  >
                    {m.isPending ? "Switching…" : "Switch"}
                  </Button>
                </div>
              </>
            )}
          </Dialog>
        </Modal>
      </ModalOverlay>
    </DialogTrigger>
  );
}
