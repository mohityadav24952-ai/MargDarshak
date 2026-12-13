"use client";
import type { SegmentProgress } from "@/lib/api/types";
import { MODE_LABEL, placeName } from "@/lib/format";
import { ProvenanceBadge } from "@/components/provenance/ProvenanceBadge";

function segName(s: string): string {
  const [pair = "", date] = s.split("@");
  const [a = "", b = ""] = pair.split(">");
  return `${placeName(a)} → ${placeName(b)}${date ? ` · ${date}` : ""}`;
}

/** Live progress of a search run (aria-live) with why a segment is empty. */
export function SearchProgress({ progress, running }: { progress: SegmentProgress[]; running: boolean }) {
  const done = progress.filter((p) => p.state !== "running").length;
  return (
    <section aria-label="Search progress" className="rounded-[var(--radius-md)] border border-line bg-surface p-4">
      <p aria-live="polite" className="font-medium">
        {running ? `Searching… ${done} route segments checked` : `${done} route segments checked`}
      </p>
      {progress.length > 0 && (
        <details className="mt-2" open={running}>
          <summary className="cursor-pointer text-sm text-ink-muted">Segment details</summary>
          <ul className="mt-2 space-y-1 text-sm">
            {progress.map((p) => (
              <li key={`${p.mode}-${p.segment}`} className="flex flex-wrap items-center gap-2">
                <span className="w-14 text-ink-muted">{MODE_LABEL[p.mode] ?? p.mode}</span>
                <span>{segName(p.segment)}</span>
                {p.provenance && <ProvenanceBadge tag={{ label: p.provenance }} />}
                <span className="mono text-xs text-ink-muted">
                  {p.count} real{p.simulated_count ? ` · ${p.simulated_count} demo` : ""}
                </span>
                {p.state === "not_searched" && <span className="text-xs text-warning">Not searched (time budget)</span>}
                {p.notes.length > 0 && <span className="text-xs text-ink-muted">{p.notes.join("; ")}</span>}
              </li>
            ))}
          </ul>
        </details>
      )}
    </section>
  );
}
