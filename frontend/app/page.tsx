"use client";
/** Home (D-023, cinematic direction approved 2026-12-15): a night scene with India in relief (3D on capable
 * devices, SVG otherwise) marking only the places the traveller picked, Rahii on a ledge with one contextual
 * line, the editorial headline, and the planner (form or chat, both real) overlapping the scene. A heritage photo
 * of the destination replaces the drawn sky once one is chosen. No route, vehicle or price appears before a search. */
import { useCallback, useEffect, useState } from "react";
import { preload } from "react-dom";
import { Tab, TabList, TabPanel, Tabs } from "react-aria-components";
import { AirplaneTilt, Bed, Bus, ChatCircleText, Compass, Train } from "@phosphor-icons/react";
import { SearchForm, type PlannerRoute } from "@/components/search/SearchForm";
import { ChatPanel } from "@/components/chat/ChatPanel";
import { HeritageBackdrop } from "@/components/heritage/HeritageBackdrop";
import { Ledge } from "@/components/heritage/Ledge";
import { HeroIndiaMap } from "@/components/map/HeroIndiaMap";
import { RELIEF_TEXTURE } from "@/components/map/IndiaRelief";
import { CompassRose } from "@/components/brand/CompassRose";
import { Rahii } from "@/components/rahii/Rahii";
import { usePlannerBridge } from "@/components/rahii/bridges";
import { TravelQuote } from "@/components/content/TravelQuote";
import { contextFor } from "@/lib/content/selector";
import { destinationThemes } from "@/lib/quotes";

const FEATURES = [
  { icon: Train, title: "Trains", note: "Timetables to plan, booking on IRCTC" },
  { icon: AirplaneTilt, title: "Flights", note: "Fares labelled with their source" },
  { icon: Bus, title: "Buses", note: "Combined with rail and air" },
  { icon: Bed, title: "Hotels", note: "Near where you arrive" },
  { icon: ChatCircleText, title: "Plan by chatting", note: "In English or Hinglish" },
];

export default function Home() {
  // Perf (D-025): the relief texture is the hero's largest image; fetch it with the HTML, not after hydration.
  preload(RELIEF_TEXTURE, { as: "image", fetchPriority: "high" });
  const [route, setRoute] = useState<PlannerRoute>({ from: null, to: null, travellers: 1 });
  const [firstVisit, setFirstVisit] = useState(false);
  useEffect(() => {
    try {
      setFirstVisit(!localStorage.getItem("md.visited"));
      localStorage.setItem("md.visited", "1");
    } catch { /* private mode */ }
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
    <div className="home">
      <section aria-labelledby="h1" className="hero">
        <div className="hero-scene">
          <HeritageBackdrop destinationId={destId} originId={originId} destinationName={destName} />
          <div aria-hidden className="cloud cloud-a" />
          <div aria-hidden className="cloud cloud-b" />
          <div aria-hidden className="cloud cloud-c" />
        </div>
        <HeroIndiaMap originId={originId} destinationId={destId} />
        <CompassRose className="hero-compass" />

        <div className="hero-stage">
          <div className="hero-companion">
            <Rahii size={180} context={context} contextKey={destId ?? ""} themes={themes} partySize={party} />
            <Ledge className="hero-ledge" />
          </div>
          <div className="hero-copy">
            <p className="hero-kicker">{chosen ? "Your journey" : "Not just a journey…"}</p>
            <h1 id="h1" className="hero-title">
              {chosen && route.from && route.to ? (
                <span className="route-title">
                  <span>{route.from.city_name ?? route.from.name}</span>
                  <span aria-hidden className="route-arrow">→</span>
                  <span className="sr-only"> to </span>
                  <span>{destName}</span>
                </span>
              ) : (
                <>A deeper exploration of <span className="hero-accent">India</span></>
              )}
            </h1>
            <svg className="hero-rule" viewBox="0 0 240 16" aria-hidden focusable="false">
              <path d="M2 12 C 70 2, 160 2, 238 9" fill="none" stroke="var(--gold)" strokeWidth="1.6" strokeLinecap="round" />
            </svg>
            <p className="hero-sub">Bus, train, flight and hotel planned as one journey. Every price and time shows where it came from.</p>
          </div>
        </div>

        <div className="hero-planner">
          <Tabs className="planner-tabs" defaultSelectedKey="form">
            <TabList aria-label="How to plan" className="planner-tablist">
              <Tab id="form" className="planner-tab"><Compass aria-hidden size={18} />Plan a journey</Tab>
              <Tab id="chat" className="planner-tab"><ChatCircleText aria-hidden size={18} />Plan by chatting</Tab>
            </TabList>
            <TabPanel id="form" shouldForceMount className="planner-panel">
              <SearchForm onRouteChange={onRouteChange} />
            </TabPanel>
            <TabPanel id="chat" shouldForceMount className="planner-panel planner-panel-chat">
              <ChatPanel />
            </TabPanel>
          </Tabs>
        </div>

        <ul className="hero-features" aria-label="What you can plan">
          {FEATURES.map(({ icon: Icon, title, note }) => (
            <li key={title}>
              <Icon aria-hidden size={26} weight="light" />
              <span><strong>{title}</strong><span>{note}</span></span>
            </li>
          ))}
        </ul>
      </section>

      <section className="home-secondary" aria-labelledby="companion-h">
        <TravelQuote context={destId ? "destination_selected" : firstVisit ? "welcome" : "home"} themes={themes} partySize={party} />
        <div className="home-companion">
          <h2 id="companion-h" className="signature">With Rahii, your travel companion</h2>
          <p className="text-ink-muted">Rahii reacts to what happens on each screen: searches, bookings and anything that needs your attention. You can hide Rahii or turn off its speech and movement at the bottom of the page.</p>
        </div>
      </section>
    </div>
  );
}
