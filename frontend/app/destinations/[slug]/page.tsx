import type React from "react";
/** Destination detail (D-034): the place's photo, a short general description, well-known sights, how the planner
 * reaches it, and related places. Discovery only: no timings, prices, ratings or availability. */
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ArrowLeft, ArrowRight, Compass, MapPin } from "@phosphor-icons/react/dist/ssr";
import { CATEGORIES, DESTINATIONS, GUIDE, destinationBySlug } from "@/lib/destinations";
import { DestinationCard } from "@/components/home/DestinationCard";

export function generateStaticParams() {
  return DESTINATIONS.map((d) => ({ slug: d.slug }));
}

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const d = destinationBySlug((await params).slug);
  return { title: d ? `${d.name} · Explore India · MargDarshak` : "Explore India · MargDarshak" };
}

export default async function DestinationPage({ params }: { params: Promise<{ slug: string }> }) {
  const d = destinationBySlug((await params).slug);
  if (!d) notFound();
  const g = GUIDE[d.slug];
  const related = DESTINATIONS.filter((x) => x.slug !== d.slug && x.categories.some((c) => d.categories.includes(c))).slice(0, 4);
  const label = (id: string) => CATEGORIES.find((c) => c.id === id)?.label ?? id;
  return (
    <article className="place">
      <Link href="/destinations" className="dest-back"><ArrowLeft aria-hidden size={16} /> All destinations</Link>
      <div className="glow-wrap" style={{ "--glow": `url("${d.photo.src}")` } as React.CSSProperties}>
      <header className="place-hero">
        {/* eslint-disable-next-line @next/next/no-img-element -- Commons serves pre-sized thumbnails; no optimizer (D-033) */}
        <img src={d.photo.src.replace("/500px-", "/960px-")} srcSet={d.photo.srcSet} sizes="(min-width: 1200px) 1200px, 100vw"
          alt={d.photo.alt} width={960} height={600} fetchPriority="high" className="place-img" />
        <div className="place-head">
          <p className="place-region"><MapPin aria-hidden size={16} weight="fill" />{d.region}</p>
          <h1 className="place-name">{d.name}</h1>
          <p className="place-line">{d.line}</p>
          <ul className="place-tags" aria-label="Kind of place">
            {d.categories.map((c) => <li key={c}>{label(c)}</li>)}
          </ul>
        </div>
        <a className="place-credit" href={d.photo.credit.source} target="_blank" rel="noopener noreferrer">
          Photo: {d.photo.credit.author}, {d.photo.credit.license}
        </a>
      </header>
      </div>

      <div className="place-body">
        <section aria-labelledby="about-h" className="place-about">
          <h2 id="about-h" className="place-h2">About {d.name}</h2>
          <p>{g?.about}</p>
          {g?.highlights?.length ? (
            <>
              <h3 className="place-h3">Well-known sights</h3>
              <ul className="place-sights">{g.highlights.map((h) => <li key={h}>{h}</li>)}</ul>
            </>
          ) : null}
        </section>
        <aside className="place-plan" aria-labelledby="plan-h">
          <Compass aria-hidden size={28} weight="light" className="place-plan-icon" />
          <h2 id="plan-h" className="place-h2">Plan a journey</h2>
          {d.plan.straightKm ? (
            <p>MargDarshak doesn&apos;t plan to {d.name} yet. It plans to <strong>{d.plan.cityName}</strong>, the nearest city it
              covers, about {d.plan.straightKm} km away in a straight line. The last stretch is up to you.</p>
          ) : (
            <p>MargDarshak plans bus, train and flight options to {d.name}, with every price and time labelled by its source.</p>
          )}
          <Link href={`/?to=${d.slug}`} className="place-cta">Plan a journey to {d.plan.straightKm ? d.plan.cityName : d.name} <ArrowRight aria-hidden size={18} /></Link>
          <p className="place-fine">Prices and availability appear only after a search.</p>
        </aside>
      </div>

      {related.length > 0 && (
        <section aria-labelledby="rel-h" className="place-related">
          <h2 id="rel-h" className="section-title">You might also like</h2>
          <div className="dest-grid">{related.map((r) => <DestinationCard key={r.slug} d={r} href={`/destinations/${r.slug}`} />)}</div>
        </section>
      )}
    </article>
  );
}
