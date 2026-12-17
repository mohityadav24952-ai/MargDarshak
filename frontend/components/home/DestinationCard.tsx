"use client";
import type React from "react";
/** One Explore India card: the place's own photo, name, state and a short line. Discovery only: no price,
 * rating or availability. The whole card is one control (a link or a button); the photo credit sits above it. */
import Link from "next/link";
import { ArrowUpRight, MapPin } from "@phosphor-icons/react";
import type { Destination } from "@/lib/destinations";

type Props = { d: Destination; href?: string; onSelect?: (d: Destination) => void; eager?: boolean };

export function DestinationCard({ d, href, onSelect, eager = false }: Props) {
  const label = href?.startsWith("/destinations") ? `${d.name}, ${d.region}: see the destination` : `Plan a trip to ${d.name}, ${d.region}`;
  return (
    <article className="dest-card" style={{ "--glow": `url("${d.photo.src}")` } as React.CSSProperties}>
      {/* eslint-disable-next-line @next/next/no-img-element -- Commons serves pre-sized thumbnails; no optimizer (D-033) */}
      <img src={d.photo.src} srcSet={d.photo.srcSet} sizes="(min-width: 1200px) 300px, (min-width: 640px) 45vw, 92vw"
        alt={d.photo.alt} width={500} height={360} loading={eager ? "eager" : "lazy"} decoding="async" className="dest-img"
        onError={(e) => { e.currentTarget.hidden = true; }} />
      <div className="dest-text">
        <h3 className="dest-name">{d.name}</h3>
        <p className="dest-region"><MapPin aria-hidden size={14} weight="fill" />{d.region}</p>
        <p className="dest-line">{d.line}</p>
      </div>
      <span aria-hidden className="dest-go"><ArrowUpRight size={16} weight="bold" /></span>
      {href ? (
        <Link href={href} className="dest-hit" aria-label={label} />
      ) : (
        <button type="button" className="dest-hit" aria-label={label} onClick={() => onSelect?.(d)} />
      )}
      <a className="dest-credit" href={d.photo.credit.source} target="_blank" rel="noopener noreferrer">
        Photo: {d.photo.credit.author}, {d.photo.credit.license}
      </a>
    </article>
  );
}
