"use client";
/** App shell (D-023): brand, primary navigation (only destinations that work), notifications, the Demo/Live
 * notice, the backend wake gate, the work-in-progress panel (D-026) and a quiet footer with the visuals setting and data-honesty note. */
import Link from "next/link";
import { usePathname } from "next/navigation";
import { DemoBanner } from "./DemoBanner";
import { WakeGate } from "./WakeGate";
import { BusyNotice } from "./BusyNotice";
import { NotificationBell } from "./NotificationBell";
import { ConnectionStatus } from "./ConnectionStatus";
import { RahiiRuntime } from "@/components/rahii/runtime";
import { RahiiSettings } from "@/components/rahii/RahiiSettings";
import { PolicyAssistantDrawer } from "@/components/chat/PolicyAssistantDrawer";
import { LookSwitch } from "./LookSwitch";
import { Ambient } from "./Ambient";
import { CompassMark } from "@/components/brand/CompassMark";
import { useAppStore } from "@/lib/store";
import { useSessionMe } from "@/lib/api/hooks/session";

function SessionSync() {
  const ready = useAppStore((s) => s.backendAwake && (Boolean(s.sessionToken) || s.authKind === "supabase"));
  useSessionMe(ready);
  return null;
}

const NAV = [
  { href: "/", label: "Home", match: (p: string) => p === "/" || p.startsWith("/plan") || p.startsWith("/destinations") },
  { href: "/journeys", label: "My Journeys", match: (p: string) => p.startsWith("/journeys") || p.startsWith("/recovery") },
  { href: "/demo", label: "Demo Centre", match: (p: string) => p.startsWith("/demo") },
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
        <div className="site-tools"><ConnectionStatus /><NotificationBell /></div>
      </header>
      <Ambient />
      <DemoBanner />
      <LookSwitch />
      <SessionSync />
      <RahiiRuntime />
      <main id="main" className="site-main">
        <WakeGate>{children}</WakeGate>
      </main>
      <BusyNotice />
      <footer className="site-footer">
        <div className="footer-brand">
          <CompassMark size={32} />
          <p><strong>MargDarshak</strong> plans bus, train, flight and hotel as one journey across India.</p>
        </div>
        <nav aria-label="Footer" className="footer-nav">
          <Link href="/destinations">Explore destinations</Link>
          <Link href="/journeys">My Journeys</Link>
          <Link href="/demo">Demo Centre</Link>
          <Link href="/about">About</Link>
        </nav>
        <p className="footer-note">Every price and time is labelled with where it came from. Simulated data appears only in Demo Mode.
          Bookings handed to a supplier are finished on the supplier&apos;s own site. Destination photos: Wikimedia Commons, credited on each photo.</p>
        <RahiiSettings />
      </footer>
      <div aria-live="polite" id="status-live" className="sr-only" />
    </>
  );
}
