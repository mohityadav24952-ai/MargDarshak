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
      <Button className="rounded-[var(--radius-sm)] border border-ink px-3 py-1 text-sm">
        {demo ? "Switch to Live Mode" : "Switch to Demo Mode"}
      </Button>
      <ModalOverlay className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
        <Modal className="w-full max-w-md rounded-[var(--radius-lg)] bg-surface p-6 shadow-lg">
          <Dialog className="outline-none">
            {({ close }) => (
              <>
                <Heading slot="title" className="text-lg font-semibold">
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
                  <Button className="rounded-[var(--radius-sm)] px-3 py-2" onPress={close}>Cancel</Button>
                  <Button
                    className="rounded-[var(--radius-sm)] bg-teal px-3 py-2 text-surface"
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
