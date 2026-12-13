import { CheckCircle, CircleNotch, Circle, Warning, XCircle } from "@phosphor-icons/react/dist/ssr";
import { legTone, LEG_STATUS, type Tone } from "@/lib/status";

const ICON = { ok: CheckCircle, bad: XCircle, warn: Warning, busy: CircleNotch, neutral: Circle } as const;
const CLS: Record<Tone, string> = {
  ok: "border-success text-success",
  bad: "border-danger text-danger",
  warn: "border-warning text-warning",
  busy: "border-line text-ink",
  neutral: "border-line text-ink-muted",
};

export function StatusPill({ status, label }: { status: string; label?: string }) {
  const tone = legTone(status);
  const Icon = ICON[tone];
  return (
    <span className={`inline-flex items-center gap-1 rounded-[var(--radius-sm)] border px-1.5 text-xs leading-5 ${CLS[tone]}`}>
      <Icon aria-hidden size={12} weight="bold" className={tone === "busy" ? "motion-safe:animate-spin" : ""} />
      {label ?? LEG_STATUS[status] ?? status}
    </span>
  );
}
