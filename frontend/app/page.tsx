"use client";
/** Home: editorial hero over a journey-aware heritage photograph, the planner bar, the chosen companion with a
 * contextual line, a quiet travel quote; conversational planning below (form always works without AI). */
import { useCallback, useEffect, useState } from "react";
import { SearchForm, type PlannerRoute } from "@/components/search/SearchForm";
import { ChatPanel } from "@/components/chat/ChatPanel";
import { HeritageBackdrop } from "@/components/heritage/HeritageBackdrop";
import { MascotDialogue } from "@/components/content/MascotDialogue";
import { TravelQuote } from "@/components/content/TravelQuote";
import { CompanionPicker } from "@/components/companion/CompanionPicker";
import { contextFor } from "@/lib/content/selector";
import { dayPartIST, destinationThemes, greeting, type DayPart } from "@/lib/quotes";

export default function Home() {
  const [route, setRoute] = useState<PlannerRoute>({ from: null, to: null, travellers: 1 });
  const [part, setPart] = useState<DayPart | null>(null);
  const [firstVisit, setFirstVisit] = useState(false);
  useEffect(() => {
    setPart(dayPartIST());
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

  return (
    <div className="grid gap-10">
      <section aria-labelledby="h1" className="hero">
        <HeritageBackdrop destinationId={destId} originId={originId} destinationName={destName} />
        <div className="hero-inner">
          <div className="hero-copy">
            {part && <p className="hero-eyebrow">{greeting(part)} · Plan · Explore · Travel</p>}
            <h1 id="h1" className="hero-title">
              {route.from && route.to ? (
                <span className="route-title">
                  <span>{route.from.city_name ?? route.from.name}</span>
                  <span aria-hidden className="route-arrow">→</span>
                  <span className="sr-only"> to </span>
                  <span>{destName}</span>
                </span>
              ) : (
                <>Find your<br />next journey</>
              )}
            </h1>
            <p className="hero-sub">Bus, train, flight and hotel across India, combined into one plan. Every price and time shows where it came from.</p>
            <MascotDialogue context={context} baseState={destId ? "listening" : "idle"} themes={themes} partySize={party}
              trigger={destId ?? ""} size={120} className="mt-4" />
          </div>
        </div>
        <div className="hero-planner">
          <SearchForm onRouteChange={onRouteChange} />
        </div>
      </section>

      <section className="home-secondary" aria-label="More ways to plan">
        <TravelQuote context={destId ? "destination_selected" : firstVisit ? "welcome" : "home"} themes={themes} partySize={party} />
        <CompanionPicker />
      </section>

      <ChatPanel />
    </div>
  );
}
