/** Per-journey Demo/Live tag, independent of the current session mode (§8.2). Text, not colour alone. */
export function ModeTag({ isDemo }: { isDemo: boolean }) {
  return isDemo ? (
    <span className="mode-tag sim-hatch" data-mode="demo">
      Demo
    </span>
  ) : (
    <span className="mode-tag" data-mode="live">
      Live
    </span>
  );
}
