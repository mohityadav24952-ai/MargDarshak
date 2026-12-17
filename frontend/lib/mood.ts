/** Time-of-day mood for a journey (D-039), from its real departure time in India Standard Time (the timezone of
 * every timetable MargDarshak shows). Morning 04:00–10:59, day 11:00–15:59, evening 16:00–19:59, night 20:00–03:59.
 * A missing or invalid time gives "neutral". Only the Cinematic look uses it. */
export type Mood = "morning" | "day" | "evening" | "night" | "neutral";

const HOUR = new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Kolkata", hour: "2-digit", hourCycle: "h23" });

export function departureMood(iso: string | null | undefined): Mood {
  if (!iso) return "neutral";
  const t = Date.parse(iso);
  if (!Number.isFinite(t)) return "neutral";
  const h = Number(HOUR.format(new Date(t)));
  if (!Number.isFinite(h)) return "neutral";
  if (h >= 4 && h < 11) return "morning";
  if (h >= 11 && h < 16) return "day";
  if (h >= 16 && h < 20) return "evening";
  return "night";
}

/** "16h 57m", "2d 4h", "45m"; null when the time is missing, invalid or already past. */
export function countdown(iso: string | null | undefined, now: number): { text: string; ms: number } | null {
  if (!iso) return null;
  const t = Date.parse(iso);
  if (!Number.isFinite(t) || t <= now) return null;
  const ms = t - now;
  const m = Math.floor(ms / 60_000);
  const d = Math.floor(m / 1440), h = Math.floor((m % 1440) / 60), mm = m % 60;
  const text = d > 0 ? `${d}d ${h}h` : h > 0 ? `${h}h ${String(mm).padStart(2, "0")}m` : `${Math.max(1, mm)}m`;
  return { text, ms };
}
