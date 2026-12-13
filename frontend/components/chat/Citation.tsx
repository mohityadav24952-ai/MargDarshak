import type { Citation as C } from "@/lib/api/types";

/** A policy citation: snippet, source link and "policy as of <date>, verify with the operator". */
export function Citation({ c, n }: { c: C; n: number }) {
  const external = c.source_url.startsWith("http");
  return (
    <li className="grid gap-0.5 rounded-[var(--radius-sm)] border border-line p-2 text-sm">
      <p className="font-medium">[{n}] {c.title} <span className="text-ink-muted">· {c.heading}</span></p>
      <blockquote className="text-ink-muted">{c.snippet}</blockquote>
      <p className="text-xs text-ink-muted">
        {c.publisher} · {external ? <a className="underline" href={c.source_url} target="_blank" rel="noopener noreferrer">source</a> : <a className="underline" href={c.source_url}>source</a>} · {c.note}
      </p>
    </li>
  );
}
