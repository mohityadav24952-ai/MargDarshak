import { CheckCircle, CircleNotch, Circle, Warning, XCircle } from "@phosphor-icons/react/dist/ssr";
import { journeyTone, JOURNEY_STATUS, legTone, LEG_STATUS } from "@/lib/status";

const ICON = { ok: CheckCircle, bad: XCircle, warn: Warning, busy: CircleNotch, neutral: Circle } as const;

/** Leg or journey status: icon + words, tone from the status (never colour alone). */
export function StatusPill({ status, label, kind = "leg", size = "sm" }: { status: string; label?: string; kind?: "leg" | "journey"; size?: "sm" | "md" }) {
  const tone = kind === "journey" ? journeyTone(status) : legTone(status);
  const Icon = ICON[tone];
  const text = label ?? (kind === "journey" ? JOURNEY_STATUS[status] : LEG_STATUS[status]) ?? status;
  return (
    <span className="status-pill" data-tone={tone} data-size={size}>
      <Icon aria-hidden size={size === "md" ? 15 : 13} weight="bold" className={tone === "busy" ? "motion-safe:animate-spin" : ""} />
      {text}
    </span>
  );
}
