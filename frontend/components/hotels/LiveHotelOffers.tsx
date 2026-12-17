"use client";
/** Live hotel prices (D-036): Google Hotels via SerpApi, fetched only when asked (each search spends shared free
 * quota). Prices and ratings are Google's, labelled LIVE or CACHED with their time; booking happens on the
 * hotel's or a booking site's own page. Nothing here is simulated, in either mode. */
import { useState } from "react";
import type React from "react";
import { ArrowSquareOut, Buildings, Star } from "@phosphor-icons/react";
import { useHotelOffers } from "@/lib/api/hooks/journeys";
import { ProvenanceBadge } from "@/components/provenance/ProvenanceBadge";
import { ErrorState } from "@/components/ui/ErrorState";
import { rupees } from "@/lib/format";

type Offer = {
  name: string; type: string; per_night_minor: number | null; total_minor: number | null; total_before_taxes_minor: number | null;
  rating: number | null; reviews: number | null; hotel_class: number | null; amenities: string[]; check_in_time: string | null;
  check_out_time: string | null; thumbnail: string | null; sources: { source: string; per_night_minor: number | null }[]; link: string;
};

const at = (iso: string | null | undefined) =>
  iso ? new Intl.DateTimeFormat("en-IN", { hour: "2-digit", minute: "2-digit", day: "numeric", month: "short", timeZone: "Asia/Kolkata" }).format(new Date(iso)) : "";

export function LiveHotelOffers({ cityId, cityName, checkIn, checkOut, adults }: { cityId: string; cityName: string; checkIn: string; checkOut: string; adults: number }) {
  const [asked, setAsked] = useState(false);
  const q = useHotelOffers(cityId, checkIn, checkOut, adults, asked);
  if (!asked) {
    return (
      <button type="button" className="btn btn-primary live-offers-ask" onClick={() => setAsked(true)}>
        <Buildings aria-hidden size={17} />Show live hotel prices in {cityName}
      </button>
    );
  }
  if (q.isLoading) return <p className="text-sm text-ink-muted" role="status">Getting live prices from Google Hotels…</p>;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const d = q.data!;
  const offers = d.offers as Offer[];
  return (
    <section className="live-offers" aria-label={`Live hotel prices in ${cityName}`}>
      <p className="live-offers-head">
        <ProvenanceBadge tag={{ label: d.label as "LIVE" | "CACHED" | "UNAVAILABLE", note: d.fetched_at ? `${d.source}, ${at(d.fetched_at)}` : d.source }} />
        <span className="text-xs text-ink-muted">
          {d.label === "UNAVAILABLE" ? d.reason : `Prices for ${adults} ${adults === 1 ? "adult" : "adults"}, whole stay, from ${d.source}${d.fetched_at ? ` at ${at(d.fetched_at)}` : ""}. They can change; the booking site has the final price.`}
        </span>
      </p>
      {offers.length > 0 && (
        <ul className="live-offers-grid">
          {offers.map((o) => (
            <li key={o.name} className="hotel-card" style={o.thumbnail ? ({ "--glow": `url("${o.thumbnail}")` } as React.CSSProperties) : undefined}>
              <div className="hotel-card-media" aria-hidden>
                {/* eslint-disable-next-line @next/next/no-img-element -- Google Hotels thumbnail, already small */}
                {o.thumbnail ? <img src={o.thumbnail} alt="" loading="lazy" referrerPolicy="no-referrer" width={320} height={200} onError={(e) => { e.currentTarget.hidden = true; }} />
                  : <Buildings size={28} weight="light" />}
              </div>
              <div className="hotel-card-body">
                <h5 className="hotel-card-name">{o.name}</h5>
                <p className="text-xs text-ink-muted">
                  {o.hotel_class ? `${o.hotel_class}-star ${o.type}` : o.type}
                  {o.rating != null && <> · <Star aria-hidden size={12} weight="fill" className="inline align-[-1px]" /> {o.rating.toFixed(1)} on Google{o.reviews ? ` (${o.reviews.toLocaleString("en-IN")} reviews)` : ""}</>}
                </p>
                <p className="hotel-card-price">
                  {o.total_minor != null ? <><strong>{rupees(o.total_minor)}</strong> <span className="text-xs text-ink-muted">total{o.per_night_minor != null ? `, ${rupees(o.per_night_minor)}/night` : ""}</span></>
                    : <span className="text-sm text-ink-muted">No price shown for these dates</span>}
                </p>
                {o.amenities.length > 0 && <p className="text-xs text-ink-muted">{o.amenities.slice(0, 4).join(" · ")}</p>}
                {o.sources.length > 0 && (
                  <p className="text-xs text-ink-muted">Also on: {o.sources.map((s) => `${s.source}${s.per_night_minor != null ? ` ${rupees(s.per_night_minor)}/night` : ""}`).join(", ")}</p>
                )}
                <a className="btn btn-secondary hotel-card-go" href={o.link} target="_blank" rel="noopener noreferrer">
                  View and book<ArrowSquareOut aria-hidden size={14} /><span className="sr-only"> {o.name} (opens in a new tab)</span>
                </a>
              </div>
            </li>
          ))}
        </ul>
      )}
      <a className="text-sm underline" href={d.search_url} target="_blank" rel="noopener noreferrer">See all hotels in {cityName} on Google<span className="sr-only"> (opens in a new tab)</span></a>
    </section>
  );
}
