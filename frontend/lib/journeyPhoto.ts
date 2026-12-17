/** A stable photo for any journey (D-039). Order: the catalogue destination's own photo, then the covered city's
 * heritage photo from cityPhotos.json (built from the licensed heritage dataset by scripts/build_city_photos.py),
 * then MargDarshak's own illustration. Deterministic: the same destination always gets the same picture.
 * Captions say what the picture is: a site "near" the city is labelled with its distance, and the fallback is
 * labelled as an illustration, so a generic picture never passes as a photo of the place. */
import CITY_PHOTOS from "./cityPhotos.json";
import { photoForPlace, titleDestination, type PhotoCredit } from "./destinations";

export type JourneyPhoto = {
  src: string; srcSet?: string; alt: string; caption: string; credit: PhotoCredit | null;
  kind: "destination" | "city" | "nearby" | "illustration";
};

type CityPhoto = { name: string; src: string; srcSet: string; alt: string; site: string; tier: "city" | "nearby"; km: number; credit: PhotoCredit };
const CITIES = CITY_PHOTOS as Record<string, CityPhoto>;
const BY_NAME = new Map(Object.entries(CITIES).map(([id, c]) => [c.name.toLowerCase(), id]));

export const ILLUSTRATION: JourneyPhoto = {
  src: "/scenery/hero-journey.webp", alt: "Illustration of a train and a plane crossing India", caption: "Illustration",
  credit: null, kind: "illustration",
};

/** By a city id ("city:goa") or a display name ("Goa"). */
export function photoForCity(idOrName: string | null | undefined): JourneyPhoto {
  const raw = (idOrName ?? "").trim();
  if (!raw) return ILLUSTRATION;
  const own = photoForPlace(raw);
  if (own) return { src: own.src, srcSet: own.srcSet, alt: own.alt, caption: own.name, credit: own.credit, kind: "destination" };
  const id = raw.startsWith("city:") ? raw.toLowerCase() : BY_NAME.get(raw.toLowerCase());
  const c = id ? CITIES[id] : undefined;
  if (!c) return ILLUSTRATION;
  const near = c.tier === "nearby" || c.km > 15;
  return { src: c.src, srcSet: c.srcSet, alt: c.alt, credit: c.credit, kind: c.tier,
    caption: near ? `${c.site}, near ${c.name} (about ${c.km} km)` : `${c.site}, ${c.name}` };
}

export const photoForJourneyTitle = (title: string) => photoForCity(titleDestination(title));
