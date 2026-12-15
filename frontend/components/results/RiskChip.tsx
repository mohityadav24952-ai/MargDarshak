import { CheckCircle, Question, Warning, WarningOctagon } from "@phosphor-icons/react/dist/ssr";

/** Connection risk from the backend (domain RiskLevel: SAFE, TIGHT, RISKY). Icon + text, never colour alone;
 * an unknown value is shown as-is in a neutral tone rather than guessed. */
const KNOWN = {
  SAFE: { text: "Safe connection", Icon: CheckCircle },
  TIGHT: { text: "Tight connection", Icon: Warning },
  RISKY: { text: "Risky connection", Icon: WarningOctagon },
} as const;

export function RiskChip({ level, minutes }: { level: string; minutes?: number }) {
  const k = KNOWN[level as keyof typeof KNOWN];
  const Icon = k?.Icon ?? Question;
  return (
    <span className="risk-chip" data-level={k ? level : "unknown"}>
      <Icon aria-hidden size={13} weight="bold" />
      <span>{k?.text ?? `Connection risk: ${level.toLowerCase()}`}{minutes !== undefined ? `, ${minutes} min spare` : ""}</span>
    </span>
  );
}
