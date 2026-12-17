/** A page banner on one of the catalogue's credited Commons photos (D-034): eyebrow, heading slot, credit. */
import type { ReactNode } from "react";
import type { Destination } from "@/lib/destinations";

export function PhotoBanner({ photo, eyebrow, children, aside }: {
  photo: Destination["photo"] & { caption?: string }; eyebrow?: string; children: ReactNode; aside?: ReactNode;
}) {
  return (
    <header className="photo-banner">
      {/* eslint-disable-next-line @next/next/no-img-element -- Commons serves pre-sized thumbnails (D-033) */}
      <img src={photo.src.replace("/500px-", "/960px-")} srcSet={photo.srcSet} sizes="(min-width: 1200px) 1200px, 100vw" alt=""
        width={960} height={600} className="photo-banner-img" />
      <div className="photo-banner-body">
        {eyebrow && <p className="page-eyebrow">{eyebrow}</p>}
        {children}
      </div>
      {aside && <div className="photo-banner-aside">{aside}</div>}
      <a className="photo-banner-credit" href={photo.credit.source} target="_blank" rel="noopener noreferrer">
        {photo.caption ? `${photo.caption}. ` : ""}Photo: {photo.credit.author}, {photo.credit.license}
      </a>
    </header>
  );
}
