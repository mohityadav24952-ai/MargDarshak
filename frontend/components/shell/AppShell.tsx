"use client";
/** App shell (D-023): brand, primary navigation (only destinations that work), notifications, the Demo/Live
 * notice, the backend wake gate and a quiet footer with the visuals setting and data-honesty note. */
import Link from "next/link";
import { usePathname } from "next/navigation";
import { DemoBanner } from "./DemoBanner";
import { WakeGate } from "./WakeGate";
import { NotificationBell } from "./NotificationBell";
import { VisualSetting } from "./VisualSetting";
import { PolicyAssistantDrawer } from "@/components/chat/PolicyAssistantDrawer";
import { CompassMark } from "@/components/brand/CompassMark";
import { useAppStore } from "@/lib/store";
import { useSessionMe } from "@/lib/api/hooks/session";

function SessionSync() {
  const ready = useAppStore((s) => s.backendAwake && (Boolean(s.sessionToken) || s.authKind === "supabase"));
  useSessionMe(ready);
  return null;
}

const NAV = [
  { href: "/", label: "Plan", match: (p: string) => p === "/" || p.startsWith("/plan") },
  { href: "/journeys", label: "My journeys", match: (p: string) => p.startsWith("/journeys") || p.startsWith("/recovery") },
  { href: "/demo", label: "Demo centre", match: (p: string) => p.startsWith("/demo") },
  { href: "/about", label: "About", match: (p: string) => p.startsWith("/about") },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const path = usePathname() ?? "/";
  return (
    <>
      <a href="#main" className="skip-link">Skip to content</a>
      <header className="site-header">
        <Link href="/" className="brand" aria-label="MargDarshak home">
          <CompassMark size={40} />
          <span className="brand-lockup">
            <span className="brand-word">MargDarshak</span>
            <span className="brand-tag" aria-hidden>Plan · Travel · Explore</span>
          </span>
        </Link>
        <nav aria-label="Main" className="site-nav">
          {NAV.map((n) => (
            <Link key={n.href} href={n.href} className="nav-link" aria-current={n.match(path) ? "page" : undefined}>{n.label}</Link>
          ))}
          <PolicyAssistantDrawer />
        </nav>
        <div className="site-tools"><NotificationBell /></div>
      </header>
      <DemoBanner />
      <SessionSync />
      <main id="main" className="site-main">
        <WakeGate>{children}</WakeGate>
      </main>
      <footer className="site-footer">
        <p>Every price and time is labelled with where it came from. Simulated data appears only in Demo Mode.</p>
        <VisualSetting />
      </footer>
      <div aria-live="polite" id="status-live" className="sr-only" />
    </>
  );
}
