"use client";
/** A journey's picture with a fixed aspect box (no layout shift), a shimmer while loading and the illustration
 * if the photo fails, so the image area is never blank or broken (D-039). */
import { useState } from "react";
import { ILLUSTRATION, type JourneyPhoto } from "@/lib/journeyPhoto";

export function JourneyImage({ photo, sizes = "(min-width: 900px) 360px, 100vw", className = "", eager = false }: {
  photo: JourneyPhoto; sizes?: string; className?: string; eager?: boolean;
}) {
  const [failed, setFailed] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const p = failed ? ILLUSTRATION : photo;
  return (
    <span className={`jimg ${className}`} data-loaded={loaded ? "" : undefined} data-kind={p.kind}>
      {/* eslint-disable-next-line @next/next/no-img-element -- Commons serves pre-sized thumbnails (D-033) */}
      <img key={p.src} src={p.src} srcSet={p.srcSet} sizes={p.srcSet ? sizes : undefined} alt="" width={500} height={340}
        loading={eager ? "eager" : "lazy"} decoding="async" ref={(el) => { if (el?.complete && el.naturalWidth) setLoaded(true); }}
        onLoad={() => setLoaded(true)} onError={() => { if (!failed) { setFailed(true); setLoaded(false); } }} />
      <span className="jimg-caption">{p.caption}</span>
    </span>
  );
}
