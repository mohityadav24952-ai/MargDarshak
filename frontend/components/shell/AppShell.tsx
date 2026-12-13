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
      <header className="mx-auto flex w-full max-w-[1200px] flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3 md:px-6">
        <Link href="/" className="flex items-center gap-2 font-semibold text-ink no-underline hover:text-ink">
          <span aria-hidden className="inline-block h-5 w-4 rounded-t-full border-2 border-ink bg-surface" style={{ borderTopColor: "var(--saffron)" }} />
          <span style={{ fontFamily: "var(--font-display)" }} className="text-lg">MargDarshak</span>
        </Link>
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
