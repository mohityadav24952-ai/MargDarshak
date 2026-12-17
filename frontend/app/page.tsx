"use client";
/** Home (D-033, D-035): the train-and-plane route illustration (user-supplied artwork, cropped) behind the header, the editorial
 * headline, the one primary Rahii on a ledge, and the real planner (form or chat) floating over the photo's foot.
 * Below: Explore India (8 of the 20 destinations, each opening the planner with that place set), Why MargDarshak, and
 * a quiet second Rahii. No route, vehicle or price appears before a search. */
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import Link from "next/link";
import { Tab, TabList, TabPanel, Tabs } from "react-aria-components";
import { ArrowRight, ChatCircleText, Compass, MapPin } from "@phosphor-icons/react";
import { SearchForm, type PlannerPrefill, type PlannerRoute } from "@/components/search/SearchForm";
import { ChatPanel } from "@/components/chat/ChatPanel";
import { HeritageBackdrop } from "@/components/heritage/HeritageBackdrop";
import { usePlannerBridge } from "@/components/rahii/bridges";
import { DestinationCard } from "@/components/home/DestinationCard";
import { WhyMargDarshak } from "@/components/home/WhyMargDarshak";
import { RahiiCompanion } from "@/components/home/RahiiCompanion";
import { HeroCompanion, RahiiScrollHint } from "@/components/home/HeroCompanion";
import { RAHII_ENABLED } from "@/lib/features";
import { contextFor } from "@/lib/content/selector";
import { destinationThemes } from "@/lib/quotes";
import { DESTINATIONS, FEATURED, destinationBySlug, type Destination } from "@/lib/destinations";

function Tricolour() {
  return (
    <svg aria-hidden viewBox="0 0 18 12" width="18" height="12" className="tricolour">
      <rect width="18" height="4" fill="#FF9933" /><rect y="4" width="18" height="4" fill="#FFFFFF" />
      <rect y="8" width="18" height="4" fill="#138808" /><circle cx="9" cy="6" r="1.5" fill="none" stroke="#000080" strokeWidth="0.6" />
    </svg>
  );
}

/** Shown in the Cinematic hero (D-040). Cities are ids from backend/data/seeds/cities.csv. */
type QuickCity = { id: string; name: string; state: string };
type QuickRoute = { from: QuickCity; to: QuickCity };
const QUICK_ROUTES: QuickRoute[] = [
  { from: { id: "city:dehradun", name: "Dehradun", state: "Uttarakhand" }, to: { id: "city:goa", name: "Goa", state: "Goa" } },
  { from: { id: "city:delhi", name: "Delhi", state: "Delhi" }, to: { id: "city:jaipur", name: "Jaipur", state: "Rajasthan" } },
  { from: { id: "city:mumbai", name: "Mumbai", state: "Maharashtra" }, to: { id: "city:udaipur", name: "Udaipur", state: "Rajasthan" } },
];
const cityPick = (c: QuickCity) => ({ id: c.id, kind: "city" as const, name: c.name, city_id: null, city_name: null, code: null, state: c.state });

function QuickRoutes({ onPick }: { onPick: (r: QuickRoute) => void }) {
  return (
    <div className="quick-routes" role="group" aria-label="Quick routes">
      <span className="quick-label">Quick Routes:</span>
      {QUICK_ROUTES.map((r) => (
        <button key={r.from.id + r.to.id} type="button" className="quick-chip" onClick={() => onPick(r)}
          aria-label={`Fill the planner with ${r.from.name} to ${r.to.name}`}>
          <MapPin aria-hidden size={15} />{r.from.name} <span aria-hidden>→</span> {r.to.name}
        </button>
      ))}
      <Link href="/destinations" className="quick-more" aria-label="See all destinations"><ArrowRight aria-hidden size={16} /></Link>
    </div>
  );
}

function Swash() {
  return (
    <svg aria-hidden className="landing-swash" viewBox="0 0 600 24" preserveAspectRatio="none">
      <path d="M2 18 C 140 6, 330 4, 598 12" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" />
    </svg>
  );
}

const featured = FEATURED.map((s) => destinationBySlug(s)).filter((d): d is Destination => d !== null);

export default function Home() {
  const [route, setRoute] = useState<PlannerRoute>({ from: null, to: null, travellers: 1 });
  const [firstVisit, setFirstVisit] = useState(false);
  const [prefill, setPrefill] = useState<PlannerPrefill | null>(null);
  const [note, setNote] = useState("");
  const plannerRef = useRef<HTMLDivElement>(null);
  const rootRef = useRef<HTMLDivElement>(null);

  // The photo starts at the top of the page, behind the header and the mode notice: measure how far down this
  // page begins and pull the photo layer up by that much.
  useLayoutEffect(() => {
    const el = rootRef.current;
    if (!el) return;
    const set = () => el.style.setProperty("--landing-top", `${Math.max(0, el.getBoundingClientRect().top + window.scrollY)}px`);
    set();
    const ro = new ResizeObserver(set);
    ro.observe(document.body);
    return () => ro.disconnect();
  }, []);

  const pick = useCallback((d: Destination, scroll = true) => {
    setPrefill({ to: { id: d.plan.cityId, kind: "city", name: d.plan.cityName, city_id: null, city_name: null, code: null, state: d.region }, key: Date.now() });
    setNote(d.plan.straightKm
      ? `MargDarshak doesn't plan to ${d.name} yet, so the destination is set to ${d.plan.cityName}, the nearest city it covers (about ${d.plan.straightKm} km away in a straight line). Now choose where you're starting from.`
      : `Destination set to ${d.name}. Now choose where you're starting from.`);
    if (scroll) {
      const el = plannerRef.current;
      el?.scrollIntoView({ behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "center" });
      window.setTimeout(() => el?.querySelector<HTMLInputElement>('[role="combobox"]')?.focus({ preventScroll: true }), 50);
    }
  }, []);

  useEffect(() => {
    try {
      setFirstVisit(!localStorage.getItem("md.visited"));
      localStorage.setItem("md.visited", "1");
    } catch { /* private mode */ }
    const d = destinationBySlug(new URLSearchParams(window.location.search).get("to"));
    if (d) pick(d);
  }, [pick]);

  // Quick routes fill both planner fields with real city ids; nothing is searched until the traveller presses Explore.
  const quick = useCallback((r: QuickRoute) => {
    setPrefill({ from: cityPick(r.from), to: cityPick(r.to), key: Date.now() });
    setNote(`${r.from.name} to ${r.to.name} is filled in. Pick a date and press Explore Journeys.`);
    plannerRef.current?.querySelector<HTMLElement>('input[type="date"], [data-field="date"] input')?.focus({ preventScroll: true });
  }, []);

  const onRouteChange = useCallback((r: PlannerRoute) => setRoute(r), []);
  const destId = route.to ? route.to.city_id ?? route.to.id : null;
  const originId = route.from ? route.from.city_id ?? route.from.id : null;
  const destName = route.to ? route.to.city_name ?? route.to.name : null;
  const party = destId ? route.travellers : null; // the default "1 traveller" is not a choice yet
  const themes = destinationThemes(destId, party);
  const context = contextFor({ hasDestination: Boolean(destId), firstVisit });
  const chosen = Boolean(route.from && route.to);
  usePlannerBridge(originId, destId);

  return (
    <div className="landing" ref={rootRef}>
      <div className="landing-sky">
        {/* eslint-disable-next-line @next/next/no-img-element -- static WebP in /public, already sized (D-035) */}
        <img src="/scenery/hero-journey.webp" alt="" width={670} height={625} fetchPriority="high" decoding="async" className="landing-art" />
        {/* Cinematic only (D-040): the user's reference artwork with its baked-in UI erased (scripts/build_hero_golden.py). */}
        {/* eslint-disable-next-line @next/next/no-img-element -- static WebP in /public, already sized */}
        <img src="/scenery/hero-golden-routes.webp" srcSet="/scenery/hero-golden-routes-960.webp 960w, /scenery/hero-golden-routes.webp 1505w"
          sizes="100vw" alt="" width={1505} height={915} decoding="async" className="landing-golden" />
        {destId && <div className="landing-heritage"><HeritageBackdrop destinationId={destId} originId={originId} destinationName={destName} /></div>}
      </div>

      <section aria-labelledby="h1" className="landing-hero">
        <div className="landing-copy">
          <p className="landing-eyebrow"><Tricolour />{chosen ? "Your journey" : "Discover India"}</p>
          <h1 id="h1" className="landing-title">
            {chosen && route.from && route.to ? (
              <span className="route-title">
                <span>{route.from.city_name ?? route.from.name}</span>
                <span aria-hidden className="route-arrow">→</span>
                <span className="sr-only"> to </span>
                <span>{destName}</span>
              </span>
            ) : (
              <>India is waiting.<br /><em className="landing-accent">Find your way.<Swash /></em></>
            )}
          </h1>
          <p className="landing-sub">From mountain mornings to coastal sunsets. One journey, thoughtfully planned.</p>
          <QuickRoutes onPick={quick} />
        </div>
        {RAHII_ENABLED && <div className="landing-rahii">
          <HeroCompanion size={180} side="left" context={context} contextKey={destId ?? ""} themes={themes} partySize={party} />
        </div>}
        <RahiiScrollHint />
        {!destId && <p className="landing-photo-credit">Illustration of a sample route, not live data</p>}
      </section>

      <div className="landing-planner" id="plan" ref={plannerRef}>
        <div className="landing-planner-head">
          <h2 className="landing-planner-title">Plan your journey</h2>
          <span className="landing-planner-tag">Smart · Reliable · Multimodal</span>
        </div>
        <p className="landing-note" aria-live="polite">{note}</p>
        <Tabs className="planner-tabs" defaultSelectedKey="form">
          <TabList aria-label="How to plan" className="planner-tablist">
            <Tab id="form" className="planner-tab"><Compass aria-hidden size={18} />Plan a journey</Tab>
            <Tab id="chat" className="planner-tab"><ChatCircleText aria-hidden size={18} />Plan by chatting</Tab>
          </TabList>
          <TabPanel id="form" shouldForceMount className="planner-panel">
            <SearchForm onRouteChange={onRouteChange} prefill={prefill} submitLabel="Explore Journeys" />
          </TabPanel>
          <TabPanel id="chat" shouldForceMount className="planner-panel planner-panel-chat">
            <ChatPanel />
          </TabPanel>
        </Tabs>
      </div>

      <section className="explore" aria-labelledby="explore-h">
        <div className="section-head">
          <div>
            <h2 id="explore-h" className="section-title">Explore India</h2>
            <p className="section-sub">From the Himalayas to the Backwaters, discover incredible destinations.</p>
          </div>
          <Link href="/destinations" className="section-link">View all {DESTINATIONS.length} destinations <ArrowRight aria-hidden size={16} /></Link>
        </div>
        <div className="dest-grid">
          {featured.map((d) => <DestinationCard key={d.slug} d={d} onSelect={pick} />)}
        </div>
      </section>

      <div className={`landing-lower${RAHII_ENABLED ? "" : " no-companion"}`}>
        <WhyMargDarshak />
        <RahiiCompanion />
      </div>
    </div>
  );
}
