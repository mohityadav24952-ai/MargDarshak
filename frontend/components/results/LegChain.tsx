import { Bus, Train, AirplaneTilt, ArrowRight } from "@phosphor-icons/react/dist/ssr";
import type { LegOut } from "@/lib/api/types";
import { placeName, time } from "@/lib/format";

const MODE_ICON = { FLIGHT: AirplaneTilt, TRAIN: Train, BUS: Bus } as const;

/** Compact mode chain: [Bus] Dehradun → Delhi [Flight] → Bengaluru. */
export function LegChain({ legs }: { legs: LegOut[] }) {
  return (
    <ol className="flex flex-wrap items-center gap-x-2 gap-y-1 text-sm" aria-label="Legs">
      {legs.map((l, i) => {
        const Icon = MODE_ICON[l.mode as keyof typeof MODE_ICON] ?? ArrowRight;
        return (
          <li key={l.seq} className="flex items-center gap-1">
            {i === 0 && <span>{placeName(l.from_city)}</span>}
            <span className={`inline-flex items-center gap-1 rounded-[var(--radius-sm)] px-1 ${l.is_simulated ? "sim-hatch text-sim" : "bg-surface-2"}`}>
              <Icon aria-hidden size={14} />
              <span className="sr-only">{l.mode.toLowerCase()} </span>
              <span className="mono text-xs">{time(l.depart_at)}</span>
            </span>
            <ArrowRight aria-hidden size={12} />
            <span>{placeName(l.to_city)}</span>
          </li>
        );
      })}
    </ol>
  );
}
