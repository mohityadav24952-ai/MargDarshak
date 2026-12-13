/** Per-journey Demo/Live tag, independent of the current session mode (§8.2). Text, not colour alone. */
export function ModeTag({ isDemo }: { isDemo: boolean }) {
  return isDemo ? (
    <span className="sim-hatch inline-flex items-center rounded-[var(--radius-sm)] border border-sim px-2 py-0.5 text-xs font-medium text-sim">
      Demo
    </span>
  ) : (
    <span className="inline-flex items-center rounded-[var(--radius-sm)] border border-line px-2 py-0.5 text-xs font-medium">
      Live
    </span>
  );
}
