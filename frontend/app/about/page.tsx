/** About (cinematic stage 10, D-023): how a plan is made, what every label means, Demo vs Live, privacy, and the
 * sources and credits behind the data, maps, photos and artwork. Facts here mirror docs/DATA_SOURCES.md. */
import { PhotoBanner } from "@/components/ui/PhotoBanner";
import { RahiiFigure } from "@/components/home/RahiiFigure";
import { FORT_PHOTO } from "@/lib/destinations";
import type { Metadata } from "next";
import Link from "next/link";
import { ProvenanceBadge } from "@/components/provenance/ProvenanceBadge";
import { LABEL_MEANING } from "@/lib/provenance";
import type { ProvenanceTagOut } from "@/lib/api/types";

export const metadata: Metadata = {
  title: "About · MargDarshak",
  description: "How MargDarshak plans bus, train, flight and hotel journeys across India, and how every price and time is labelled with its source.",
};

const LABELS: ProvenanceTagOut["label"][] = ["LIVE", "CACHED", "STATIC", "ESTIMATED", "HANDOFF", "SIMULATED", "UNAVAILABLE"];

const STEPS = [
  { title: "You describe the trip", body: "From, to, date, travellers, and optionally a budget, a deadline and the ways you are happy to travel. Typing it as a sentence works too; names and contact details never reach an AI model." },
  { title: "Each leg is looked up", body: "Trains come from a published timetable snapshot, flights from flight-search providers within free quotas, road legs from distance estimates. Every lookup is shown while the search runs." },
  { title: "Legs are joined and ranked", body: "Plain code joins legs with safe connection buffers, drops combinations that miss your window, budget or deadline, and ranks the rest. The AI never invents or reorders options." },
  { title: "You book, leg by leg", body: "Trains are booked on IRCTC and flights on the airline or agent site; you enter the reference here. In Demo Mode a simulator stands in and issues no ticket." },
];

const SOURCES = [
  { what: "Train stations, trains and stops", src: "Datameet Indian Railways dataset, 2016 snapshot", licence: "CC0", note: "Timings may be outdated and running days are not verified; check on IRCTC." },
  { what: "Airports", src: "OurAirports", licence: "Public domain", note: "" },
  { what: "Flight fares", src: "Ignav and SerpApi Google Flights", licence: "Commercial APIs, free quotas", note: "Shown as Live or Cached with the fetch time." },
  { what: "Hotels", src: "OpenStreetMap via Overpass", licence: "© OpenStreetMap contributors, ODbL", note: "Properties only; prices and rooms are on the property's site." },
  { what: "Hotel prices", src: "Google Hotels via SerpApi", licence: "Commercial API, free quota", note: "Fetched only when you ask; shown as Live or Cached with the fetch time." },
  { what: "Road legs and cabs", src: "Computed distance estimates", licence: "Own calculation", note: "Always shown as an estimate range." },
  { what: "Map of India", src: "Natural Earth boundaries and shaded relief", licence: "Public domain", note: "India point-of-view boundaries." },
  { what: "Destination photos", src: "Wikimedia Commons", licence: "Each photo's own licence", note: "The photographer and licence are shown on every photo." },
  { what: "Fonts", src: "Fraunces, IBM Plex Sans, IBM Plex Mono", licence: "SIL Open Font License", note: "" },
];

export default function About() {
  return (
    <article className="about-page" aria-labelledby="h1">
      <PhotoBanner photo={{ ...FORT_PHOTO }} eyebrow="About MargDarshak" aside={<RahiiFigure size={130} />}>
        <h1 id="h1" className="page-title">A travel planner that shows its working</h1>
        <p className="about-lead">
          MargDarshak plans a whole journey across India: bus, train, flight and a place to stay, as one connected route.
          Every price and time carries a label saying where it came from, so you always know what is real, what is estimated and what is only a demo.
        </p>
        <Link href="/destinations" className="place-cta banner-cta">Explore India</Link>
      </PhotoBanner>

      <section aria-labelledby="how-h" className="about-section">
        <h2 id="how-h" className="step-h"><span className="chapter" aria-hidden>01</span>How a plan is made</h2>
        <div className="about-route-wrap">
          <svg className="about-route" viewBox="0 0 1000 64" preserveAspectRatio="none" aria-hidden focusable="false">
            <path d="M125,32 C200,0 260,64 375,32 S 540,0 625,32 S 800,64 875,32" />
          </svg>
        <ol className="about-steps">
          {STEPS.map((s, i) => (
            <li key={s.title}>
              <span className="step-n" aria-hidden>{String(i + 1).padStart(2, "0")}</span>
              <div><h3 className="font-semibold">{s.title}</h3><p className="text-ink-muted">{s.body}</p></div>
            </li>
          ))}
        </ol>
        </div>
      </section>

      <section aria-labelledby="labels-h" className="about-section" id="data-sources">
        <h2 id="labels-h" className="step-h"><span className="chapter" aria-hidden>02</span>What the labels mean</h2>
        <p className="text-ink-muted">Labels always pair an icon with words; colour is never the only signal.</p>
        <dl className="about-labels">
          {LABELS.map((l) => (
            <div key={l}>
              <dt><ProvenanceBadge tag={{ label: l }} size="md" /></dt>
              <dd>{LABEL_MEANING[l]}.</dd>
            </div>
          ))}
        </dl>
      </section>

      <section aria-labelledby="modes-h" className="about-section">
        <h2 id="modes-h" className="step-h"><span className="chapter" aria-hidden>03</span>Demo Mode and Live Mode</h2>
        <div className="about-two">
          <div className="summary-card">
            <h3 className="font-semibold">Demo Mode</h3>
            <p className="text-ink-muted">Adds simulated buses, hotel rooms and bookings so you can try the whole flow, including disruptions and recovery. Everything simulated carries the Simulation label and no ticket is ever issued. <Link className="underline" href="/demo">Open the demo centre</Link>.</p>
          </div>
          <div className="summary-card">
            <h3 className="font-semibold">Live Mode</h3>
            <p className="text-ink-muted">Shows only real or clearly estimated data. Simulated inventory, prices and bookings never appear, and bookings hand off to the supplier&rsquo;s own site.</p>
          </div>
        </div>
      </section>

      <section aria-labelledby="privacy-h" className="about-section">
        <h2 id="privacy-h" className="step-h"><span className="chapter" aria-hidden>04</span>Your details</h2>
        <ul className="about-list">
          <li>Traveller names are stored only for your bookings. They are never sent to an AI model, written to logs or used for analytics.</li>
          <li>Anything you type in the chat is screened before an AI model sees it, and never goes to a provider that may train on it.</li>
          <li>Cancelling or changing a confirmed booking always needs your explicit approval, which expires if unused.</li>
        </ul>
      </section>

      <section aria-labelledby="src-h" className="about-section">
        <h2 id="src-h" className="step-h"><span className="chapter" aria-hidden>05</span>Sources and credits</h2>
        <ul className="credits" aria-label="Data sources, licences and limits">
          {SOURCES.map((s) => (
            <li key={s.what} className="credit-row">
              <span className="credit-what">{s.what}</span>
              <span className="credit-src">{s.src}{s.note && <span className="credit-note">{s.note}</span>}</span>
              <span className="credit-licence">{s.licence}</span>
            </li>
          ))}
        </ul>
        <p className="text-sm text-ink-muted">Rahii, the travel companion, is MargDarshak&rsquo;s own character. Clouds, compass and scenery drawings are original artwork.</p>
      </section>
    </article>
  );
}
