"use client";
/** Per-leg alternatives: real (flight/train tables, road estimate), handoff links, simulated group. */
import { useState } from "react";
import { useAlternatives } from "@/lib/api/hooks/search";
import type { LegOut } from "@/lib/api/types";
import { dayDate, duration, money, time } from "@/lib/format";
import { ProvenanceRow } from "@/components/provenance/ProvenanceBadge";
import { ErrorState } from "@/components/ui/ErrorState";
import { Skeleton } from "@/components/ui/Skeleton";
import { EmptyState } from "@/components/ui/EmptyState";
import { FacetFilters, serializeFilters } from "./FacetFilters";

type Sort = "departure" | "duration" | "price" | "seats";

function OptionsTable({ options, caption }: { options: LegOut[]; caption: string }) {
  return (
    <table className="w-full text-sm">
      <caption className="sr-only">{caption}</caption>
      <thead className="text-left text-ink-muted">
        <tr>
          <th scope="col" className="py-1">Service</th>
          <th scope="col">Departs</th>
          <th scope="col">Arrives</th>
          <th scope="col">Duration</th>
          <th scope="col">Price</th>
          <th scope="col">Data</th>
        </tr>
      </thead>
      <tbody>
        {options.map((o) => (
          <tr key={o.option_ref} className="border-t border-line align-top">
            <td className="py-1.5">{o.summary}</td>
            <td className="mono">{o.flexible_timing ? "Flexible" : `${dayDate(o.depart_at)} ${time(o.depart_at)}`}</td>
            <td className="mono">{o.flexible_timing ? "" : time(o.arrive_at)}</td>
            <td className="mono">{duration(o.duration_min)}</td>
            <td className="mono">{money(o.price)}</td>
            <td><ProvenanceRow provenance={o.provenance} /></td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function BusOptionsList({ options }: { options: LegOut[] }) {
  return (
    <ul className="grid gap-2">
      {options.map((o) => {
        const a = (o.attributes ?? {}) as Record<string, { value: unknown } | undefined>;
        const seats = a.seats_available?.value as number | undefined;
        const amen = (a.amenities?.value as string[] | undefined) ?? [];
        return (
          <li key={o.option_ref} className="rounded-[var(--radius-sm)] border border-line bg-surface p-2 text-sm">
            <div className="flex flex-wrap justify-between gap-2">
              <span className="font-medium">{(a.operator_name?.value as string) ?? o.service_name}</span>
              <span className="mono">{money(o.price)}</span>
            </div>
            <p>{o.summary}{a.coach_make?.value ? ` · ${String(a.coach_make.value).replace(/_/g, " ")}` : ""}</p>
            <p className="mono">{time(o.depart_at)} → {time(o.arrive_at)} · {duration(o.duration_min)}{seats !== undefined ? ` · ${seats} seats left` : ""}</p>
            {amen.length > 0 && <p className="text-xs text-ink-muted">{amen.join(", ")}</p>}
            <div className="mt-1"><ProvenanceRow provenance={o.provenance} /></div>
          </li>
        );
      })}
    </ul>
  );
}

export function AlternativesPanel({ optionId, seq, mode }: { optionId: string; seq: number; mode: string }) {
  const [sel, setSel] = useState<Record<string, string[]>>({});
  const [sort, setSort] = useState<Sort>("departure");
  const q = useAlternatives(optionId, seq, serializeFilters(sel), sort);
  return (
    <section aria-labelledby="alt-h" className="grid gap-3 rounded-[var(--radius-md)] border border-line bg-surface p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="alt-h" className="font-semibold">Other options for leg {seq}</h2>
        <label className="flex items-center gap-2 text-sm">
          Sort
          <select value={sort} onChange={(e) => setSort(e.target.value as Sort)} className="rounded-[var(--radius-sm)] border border-line bg-surface px-2 py-1">
            <option value="departure">Departure</option>
            <option value="duration">Duration</option>
            <option value="price">Price</option>
            {mode === "BUS" && <option value="seats">Seats available</option>}
          </select>
        </label>
      </div>
      {q.isLoading && <Skeleton className="h-32" />}
      {q.isError && <ErrorState error={q.error} onRetry={() => q.refetch()} />}
      {q.data && (
        <div className={`grid gap-4 ${mode === "BUS" ? "md:grid-cols-[200px_1fr]" : ""}`}>
          {mode === "BUS" && <FacetFilters facets={q.data.facets as never} selected={sel} onChange={setSel} note={q.data.facets_note} />}
          <div className="grid gap-4" aria-live="polite">
            {q.data.notes.length > 0 && <p className="text-xs text-ink-muted">{q.data.notes.join("; ")}</p>}
            {q.data.groups.map((g) => (
              <div key={g.kind} className={g.kind === "simulated" ? "sim-hatch rounded-[var(--radius-sm)] border border-sim p-2" : ""}>
                <h3 className={`mb-1 text-sm font-semibold ${g.kind === "simulated" ? "text-sim" : ""}`}>
                  {g.kind === "real" ? "Real and estimated options" : g.kind === "handoff" ? "Search on supplier sites" : g.label}
                </h3>
                {g.kind === "handoff" ? (
                  <ul className="flex flex-wrap gap-3 text-sm">
                    {g.links.map((l) => (
                      <li key={l.url}><a className="underline" href={l.url} target="_blank" rel="noopener noreferrer">{l.title}</a></li>
                    ))}
                  </ul>
                ) : g.options.length === 0 ? (
                  <EmptyState title={g.kind === "simulated" ? "No demo listings match" : "No listings from real sources"} />
                ) : mode === "BUS" ? (
                  <BusOptionsList options={g.options} />
                ) : (
                  <OptionsTable options={g.options} caption={`${mode} options for leg ${seq}`} />
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
