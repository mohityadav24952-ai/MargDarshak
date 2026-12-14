/** Companion identity, time-of-day greetings and destination themes (D-017). The quote and dialogue lines
 * themselves live in resources/content (see lib/content). */
import type { CompanionId } from "./store";

export type DayPart = "morning" | "afternoon" | "evening" | "night";

/** Time of day in India (IST), so greetings match the traveller's clock in India. */
export function dayPartIST(now = new Date()): DayPart {
  const h = Number(new Intl.DateTimeFormat("en-GB", { hour: "2-digit", hour12: false, timeZone: "Asia/Kolkata" }).format(now));
  if (h >= 5 && h < 12) return "morning";
  if (h >= 12 && h < 17) return "afternoon";
  if (h >= 17 && h < 21) return "evening";
  return "night";
}

const GREETING: Record<DayPart, string> = {
  morning: "Good morning",
  afternoon: "Good afternoon",
  evening: "Good evening",
  night: "Planning late tonight",
};

export const COMPANION_INFO: Record<CompanionId, { name: string; title: string; trait: string }> = {
  rahii: { name: "Rahii", title: "The curious adventurer", trait: "Cheerful, poetic, always curious." },
  panda: { name: "Panda", title: "The happy travel buddy", trait: "Relaxed, reassuring, food-loving." },
  meowchu: { name: "Meowchu", title: "The witty explorer", trait: "Confident, observant, loves hidden gems." },
};

export function greeting(part: DayPart): string {
  return GREETING[part];
}

/** Scenery themes only for seeded cities whose setting is unambiguous; anything else gets none (no guessing). */
const CITY_THEMES: Record<string, string[]> = {
  "city:shimla": ["mountains"],
  "city:bilaspur-hp": ["mountains"],
  "city:rishikesh": ["mountains"],
  "city:dehradun": ["mountains"],
  "city:goa": ["coast"],
  "city:mumbai": ["coast"],
  "city:chennai": ["coast"],
  "city:kochi": ["coast"],
  "city:visakhapatnam": ["coast"],
  "city:mangaluru": ["coast"],
  "city:thiruvananthapuram": ["coast"],
};

export function destinationThemes(cityId: string | null | undefined, partySize?: number | null): string[] {
  const t = [...(cityId ? CITY_THEMES[cityId] ?? [] : [])];
  if (partySize === 1) t.push("solo");
  if (partySize != null && partySize > 1) t.push("group");
  return t;
}
