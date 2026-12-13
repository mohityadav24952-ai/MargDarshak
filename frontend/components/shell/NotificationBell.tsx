"use client";
/** In-app notifications (§9.3): unread count, list, mark read. Demo notifications carry the Simulation label. */
import Link from "next/link";
import { Bell } from "@phosphor-icons/react";
import { Button, Dialog, DialogTrigger, Popover } from "react-aria-components";
import { useMarkRead, useNotifications } from "@/lib/api/hooks/journeys";
import { useAppStore } from "@/lib/store";
import { ProvenanceBadge } from "@/components/provenance/ProvenanceBadge";
import { dayDate, time } from "@/lib/format";

export function NotificationBell() {
  const ready = useAppStore((s) => s.backendAwake && (Boolean(s.sessionToken) || s.authKind === "supabase"));
  const q = useNotifications(ready);
  const read = useMarkRead();
  const unread = q.data?.unread ?? 0;
  return (
    <DialogTrigger>
      <Button aria-label={`Notifications, ${unread} unread`} className="relative ml-auto rounded-[var(--radius-sm)] p-1">
        <Bell aria-hidden size={20} />
        {unread > 0 && <span className="mono absolute -right-1 -top-1 rounded-full bg-danger px-1 text-[10px] text-surface">{unread}</span>}
      </Button>
      <Popover placement="bottom end" className="w-80 rounded-[var(--radius-md)] border border-line bg-surface p-2 shadow-lg">
        <Dialog aria-label="Notifications" className="grid max-h-96 gap-1 overflow-auto outline-none">
          {!q.data?.items.length && <p className="p-2 text-sm text-ink-muted">No notifications.</p>}
          {q.data?.items.map((n) => (
            <div key={n.id} className={`grid gap-0.5 rounded-[var(--radius-sm)] p-2 text-sm ${n.read_at ? "" : "bg-surface-2"}`}>
              <p className="flex items-center gap-1 font-medium">
                {n.severity !== "info" && <span className="sr-only">{n.severity}: </span>}
                {n.title}
                {n.is_demo && <ProvenanceBadge tag={{ label: "SIMULATED", note: "Demo journey" }} />}
              </p>
              <p className="text-ink-muted">{n.body}</p>
              <p className="flex gap-2 text-xs text-ink-muted">
                {dayDate(n.created_at)} {time(n.created_at)}
                {n.journey_id && <Link className="underline" href={`/journeys/${n.journey_id}`}>Open journey</Link>}
                {!n.read_at && <button className="underline" onClick={() => read.mutate(n.id)}>Mark read</button>}
              </p>
            </div>
          ))}
        </Dialog>
      </Popover>
    </DialogTrigger>
  );
}
