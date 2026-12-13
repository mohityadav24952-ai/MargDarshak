import { CheckCircle, Warning, WarningOctagon } from "@phosphor-icons/react/dist/ssr";

const TEXT: Record<string, string> = { SAFE: "Safe connection", TIGHT: "Tight connection", RISKY: "Risky connection" };

export function RiskChip({ level, minutes }: { level: string; minutes?: number }) {
  const Icon = level === "SAFE" ? CheckCircle : level === "TIGHT" ? Warning : WarningOctagon;
  const tone = level === "SAFE" ? "text-success border-success" : level === "TIGHT" ? "text-warning border-warning" : "text-danger border-danger";
  return (
    <span className={`inline-flex items-center gap-1 rounded-[var(--radius-sm)] border px-1.5 text-xs leading-5 ${tone}`}>
      <Icon aria-hidden size={12} weight="bold" />
      {TEXT[level] ?? level}
      {minutes !== undefined && <span className="mono">· {minutes} min spare</span>}
    </span>
  );
}
