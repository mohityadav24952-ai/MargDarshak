"use client";
/** Journey-aware heritage backdrop (D-015, engine v2). The backend picks related monuments only (destination →
 * nearby → route corridor → origin → state) with rotation across visits; this component shows the first, keeps
 * it while the user plans (no timer), and moves to the next only if an image fails. Desktop gets the 1920 px
 * photo, phones a 960 px one cropped around the measured focal point; a mild tone correction from the image
 * check is applied. No related photo (or no destination) → a drawn landscape, never an unrelated monument. */
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { useEffect, useState } from "react";
import { useHeritageBackdrops, type HeritageBackdrop as Backdrop } from "@/lib/api/hooks/heritage";
import { useAppStore } from "@/lib/store";
import { PhotoCredit } from "./PhotoCredit";
import { Landscape } from "./Landscape";

/** Caption kicker from the site's real relation to the trip (D-030). Only a site in the destination itself is
 * "your destination"; a "nearby" site (up to 200 km away) says how far it is from the destination. */
function eyebrow(b: Backdrop, dest: string | null): string {
  const to = dest ?? "your destination";
  switch (b.tier) {
    case "city": return "A glimpse of your destination";
    case "nearby": return `Near ${to}, about ${Math.round(b.distance_km)} km away`;
    case "corridor": return "Along your route";
    case "origin": return "Where you set out from";
    default: return dest ? `From the region around ${dest}` : "From the region";
  }
}

export function HeritageBackdrop({
  destinationId, originId, destinationName, caption = true, className = "",
}: {
  destinationId: string | null; originId?: string | null; destinationName?: string | null; caption?: boolean; className?: string;
}) {
  const q = useHeritageBackdrops(destinationId, originId);
  const items = q.data?.items ?? [];
  const [i, setI] = useState(0);
  const [loaded, setLoaded] = useState<string | null>(null);
  const reduce = useReducedMotion() ?? false;
  const markSeen = useAppStore((s) => s.markBackdropSeen);
  useEffect(() => setI(0), [q.data]);
  const current: Backdrop | undefined = i < items.length ? items[i] : undefined;
  const shown = current && loaded === current.photo.file_title;

  useEffect(() => {
    if (shown && current) markSeen(current.photo.file_title, current.site_id);
  }, [shown, current, markSeen]);

  const p = current?.photo;
  const pos = p ? `${Math.round(p.focal_x * 100)}% ${Math.round(p.focal_y * 100)}%` : "50% 50%";
  const filter = p && (p.tone_brightness !== 1 || p.tone_contrast !== 1) ? `brightness(${p.tone_brightness}) contrast(${p.tone_contrast})` : undefined;

  return (
    <div className={`backdrop ${className}`} data-testid="heritage-backdrop" data-site={shown ? current?.site_id : undefined}>
      <Landscape />
      <AnimatePresence initial={false}>
        {current && p && (
          <motion.div key={p.file_title} className="absolute inset-0"
            initial={{ opacity: 0 }} animate={{ opacity: shown ? 1 : 0 }} exit={{ opacity: 0 }}
            transition={{ duration: reduce ? 0 : 1.1, ease: "easeOut" }}>
            <picture>
              <source media="(max-width: 767px)" srcSet={p.mobile_url} />
              <img src={p.image_url} alt="" aria-hidden decoding="async" fetchPriority="high"
                onLoad={() => setLoaded(p.file_title)} onError={() => setI((x) => x + 1)}
                className="absolute inset-0 h-full w-full object-cover" style={{ objectPosition: pos, filter }} />
            </picture>
          </motion.div>
        )}
      </AnimatePresence>
      <div className="backdrop-scrim" />
      {shown && current && caption && (
        <motion.figure className="backdrop-caption" initial={reduce ? false : { opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, delay: 0.4 }}>
          <figcaption>
            <span className="eyebrow">{eyebrow(current, destinationName ?? q.data?.destination_name ?? null)}</span>
            <span className="name">{current.site_name}</span>
            <span className="place">{current.place} · India</span>
          </figcaption>
          <PhotoCredit item={current} destinationName={destinationName ?? q.data?.destination_name ?? null} />
        </motion.figure>
      )}
    </div>
  );
}
