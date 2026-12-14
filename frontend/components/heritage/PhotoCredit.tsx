"use client";
/** Subtle photo credit ("Discover Agra · Photo: A. Savin") that opens the full attribution: monument, how it
 * relates to the destination, photographer, source, licence (linked) and the original file page. */
import { Button, Dialog, DialogTrigger, Heading, Popover } from "react-aria-components";
import type { HeritageBackdrop } from "@/lib/api/hooks/heritage";
import { ProvenanceBadge } from "@/components/provenance/ProvenanceBadge";

function relation(item: HeritageBackdrop, dest: string | null): string {
  const where = [item.district, item.state].filter(Boolean).join(", ");
  // Same 15 km rule as the server caption: beyond it the site is near the city, not in it.
  if (item.tier === "city" && item.distance_km <= 15) return `In ${dest ?? where}${item.distance_km >= 5 ? ` · ${Math.round(item.distance_km)} km from the centre` : ""}`;
  if (item.tier === "city") return `${Math.round(item.distance_km)} km from ${dest ?? "your destination"} · ${where}`;
  if (item.tier === "nearby") return `${Math.round(item.distance_km)} km from ${dest ?? "your destination"} · ${where}`;
  if (item.tier === "corridor") return `Along the way, near your route · ${where}`;
  if (item.tier === "origin") return `Near where your journey starts · ${where}`;
  return `Elsewhere in ${item.state ?? "the same state"} · ${Math.round(item.distance_km)} km from ${dest ?? "your destination"}`;
}

export function PhotoCredit({ item, destinationName }: { item: HeritageBackdrop; destinationName: string | null }) {
  return (
    <DialogTrigger>
      <Button className="credit-link" aria-label={`Photo by ${item.photo.author}, ${item.photo.license}. Show photo details`}>
        <span className="max-w-[13rem] truncate">Photo: {item.photo.author}</span>
        <span aria-hidden> · </span>
        <span>{item.photo.license}</span>
      </Button>
      <Popover placement="top end" offset={8} className="w-[20rem] rounded-[var(--radius-md)] border border-line bg-surface p-4 shadow-[var(--shadow-float)] outline-none">
        <Dialog className="grid gap-2 text-sm outline-none" aria-label="Photo details">
          <Heading slot="title" className="font-display text-lg leading-tight">{item.site_name}</Heading>
          <p className="text-ink-muted">{item.category}{item.is_unesco ? " · UNESCO World Heritage Site" : ""}</p>
          <p>{relation(item, destinationName)}</p>
          <dl className="grid grid-cols-[6.5rem_1fr] gap-x-2 gap-y-1">
            <dt className="text-ink-muted">Photographer</dt><dd>{item.photo.author}</dd>
            <dt className="text-ink-muted">Source</dt><dd>Wikimedia Commons</dd>
            <dt className="text-ink-muted">Licence</dt>
            <dd>{item.photo.license_url ? <a href={item.photo.license_url} target="_blank" rel="noopener noreferrer">{item.photo.license}</a> : item.photo.license}</dd>
            <dt className="text-ink-muted">Monument data</dt><dd>ASI list (Bhuvan) + Wikidata</dd>
          </dl>
          <div className="flex items-center justify-between gap-2 pt-1">
            <a href={item.photo.source_page} target="_blank" rel="noopener noreferrer">View original file ↗</a>
            <ProvenanceBadge tag={{ label: item.provenance }} />
          </div>
        </Dialog>
      </Popover>
    </DialogTrigger>
  );
}
