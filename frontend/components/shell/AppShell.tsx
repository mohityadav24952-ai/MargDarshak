"use client";
import Link from "next/link";
import { DemoBanner } from "./DemoBanner";
import { WakeGate } from "./WakeGate";
import { NotificationBell } from "./NotificationBell";
import { PolicyAssistantDrawer } from "@/components/chat/PolicyAssistantDrawer";
import { useAppStore } from "@/lib/store";
import { useSessionMe } from "@/lib/api/hooks/session";

function SessionSync() {
  const ready = useAppStore((s) => s.backendAwake && (Boolean(s.sessionToken) || s.authKind === "supabase"));
  useSessionMe(ready);
  return null;
}

export function AppShell({ children }: { children: React.ReactNode }) {
  return (
    <>
      <header className="flex items-center gap-4 border-b border-line bg-surface px-4 py-2">
        <Link href="/" className="font-semibold">MargDarshak</Link>
        <nav aria-label="Main" className="flex gap-3 text-sm">
          <Link href="/journeys">My journeys</Link>
          <Link href="/demo">Demo centre</Link>
          <Link href="/about">About</Link>
          <PolicyAssistantDrawer />
        </nav>
        <NotificationBell />
      </header>
      <DemoBanner />
      <SessionSync />
      <main className="mx-auto max-w-[1200px] px-4 py-6">
        <WakeGate>{children}</WakeGate>
      </main>
      <div aria-live="polite" id="status-live" className="sr-only" />
    </>
  );
}
