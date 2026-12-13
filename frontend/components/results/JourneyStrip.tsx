import type { LegOut } from "@/lib/api/types";
import { duration, placeName } from "@/lib/format";

/** Time-scaled journey strip (DESIGN.md §6, principle 4): mode segments sized by duration, transfer gaps
 * hatched, night hours shaded. Decorative summary: the same facts are in text beside it (aria-hidden). */
const MODE_COLOR: Record<string, string> = {
  FLIGHT: "var(--marg-teal)",
  TRAIN: "var(--info)",
  BUS: "var(--saffron)",
  CAB: "var(--ink-muted)",
};

type Seg = { kind: "leg" | "gap"; start: number; end: number; leg?: LegOut };

function overnight(a: number, b: number): boolean {
  for (let t = a; t < b; t += 30 * 60_000) {
    const h = Number(new Date(t).toLocaleString("en-GB", { hour: "2-digit", hour12: false, timeZone: "Asia/Kolkata" }));
    if (h >= 23 || h < 5) return true;
  }
  return false;
}

export function JourneyStrip({ legs }: { legs: LegOut[] }) {
  const timed = legs.filter((l) => l.depart_at && l.arrive_at);
  if (timed.length !== legs.length || legs.length === 0) return null;
  const segs: Seg[] = [];
  timed.forEach((l, i) => {
    const s = Date.parse(l.depart_at!);
    const e = Date.parse(l.arrive_at!);
    if (i > 0) {
      const prevEnd = Date.parse(timed[i - 1]!.arrive_at!);
      if (s > prevEnd) segs.push({ kind: "gap", start: prevEnd, end: s });
    }
    segs.push({ kind: "leg", start: s, end: e, leg: l });
  });
  const t0 = segs[0]!.start;
  const total = Math.max(1, segs[segs.length - 1]!.end - t0);
  return (
    <div aria-hidden className="relative flex h-3 w-full overflow-hidden rounded-full bg-surface-2">
      {segs.map((sg, i) => {
        const left = ((sg.start - t0) / total) * 100;
        const width = Math.max(1.5, ((sg.end - sg.start) / total) * 100);
        if (sg.kind === "gap") {
          const night = overnight(sg.start, sg.end);
          return (
            <span
              key={i}
              title={`Wait ${duration(Math.round((sg.end - sg.start) / 60000))}${night ? " (overnight)" : ""}`}
              className="absolute inset-y-0 gap-hatch"
              style={{ left: `${left}%`, width: `${width}%`, background: night ? "color-mix(in srgb, var(--ink) 18%, transparent)" : undefined }}
            />
          );
        }
        const l = sg.leg!;
        return (
          <span
            key={i}
            title={`${l.mode.toLowerCase()} ${placeName(l.from_city)} → ${placeName(l.to_city)}`}
            className={`absolute inset-y-0 ${l.is_simulated ? "sim-hatch" : ""}`}
            style={{ left: `${left}%`, width: `${width}%`, backgroundColor: MODE_COLOR[l.mode] ?? "var(--ink-muted)" }}
          />
        );
      })}
    </div>
  );
}
