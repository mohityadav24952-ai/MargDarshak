"use client";
/** Landing: conversational planning (P5) and the structured form, which always works without AI. */
import { SearchForm } from "@/components/search/SearchForm";
import { ChatPanel } from "@/components/chat/ChatPanel";

export default function Home() {
  return (
    <section aria-labelledby="h1" className="grid gap-4">
      <div>
        <h1 id="h1" className="text-2xl font-semibold">Plan a journey across India</h1>
        <p className="text-ink-muted">Bus, train, flight and hotel, combined. Every price and time shows where it came from.</p>
      </div>
      <ChatPanel />
      <h2 className="font-semibold">Or fill in the details</h2>
      <SearchForm />
    </section>
  );
}
