/** Drawn scenery shown when there is no related photograph (or no destination yet), D-023: a deep night sky with a
 * warm low horizon (behind the map), stars only high up, and layered Himalayan ridges whose crests catch the last
 * light. Static SVG, decorative only, rendered once (no filters that repaint). */
const STARS = Array.from({ length: 90 }, (_, i) => {
  // deterministic scatter (no Math.random: identical on server and client)
  const x = (i * 197.3) % 1440;
  const y = ((i * 83.7) % 300) * (i % 4 === 0 ? 0.5 : 1);
  const r = i % 9 === 0 ? 1.5 : i % 3 === 0 ? 1 : 0.6;
  return { x, y, r, o: 0.25 + ((i * 37) % 55) / 100 };
});

/** A natural ridge line: summed sines, so peaks vary without looking random-jagged. */
function ridge(base: number, amp: number, seed: number, step = 24): string {
  let d = `M0 760 L0 ${base}`;
  for (let x = 0; x <= 1440; x += step) {
    const y = base
      - amp * (0.55 * Math.abs(Math.sin((x + seed * 97) / 173)) + 0.3 * Math.abs(Math.sin((x + seed * 31) / 61)) + 0.15 * Math.sin((x + seed) / 23));
    d += ` L${x} ${y.toFixed(1)}`;
  }
  return `${d} L1440 760 Z`;
}

const FAR = ridge(470, 120, 3);
const MID = ridge(560, 80, 7, 20);
const NEAR = ridge(650, 50, 13, 16);

export function Landscape() {
  return (
    <svg className="absolute inset-0 h-full w-full" viewBox="0 0 1440 760" preserveAspectRatio="xMidYMax slice" aria-hidden focusable="false">
      <defs>
        <linearGradient id="ls-sky" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#040a17" />
          <stop offset="0.5" stopColor="#0c1a34" />
          <stop offset="0.78" stopColor="#24325a" />
          <stop offset="1" stopColor="#5b4433" />
        </linearGradient>
        <radialGradient id="ls-horizon" cx="0.7" cy="0.7" r="0.6">
          <stop offset="0" stopColor="#f6b562" stopOpacity="0.5" />
          <stop offset="0.45" stopColor="#e7924a" stopOpacity="0.12" />
          <stop offset="1" stopColor="#e7924a" stopOpacity="0" />
        </radialGradient>
        <linearGradient id="ls-far" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#4a5a80" />
          <stop offset="0.4" stopColor="#24345a" />
          <stop offset="1" stopColor="#141f38" />
        </linearGradient>
        <linearGradient id="ls-mid" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#1d2a48" />
          <stop offset="1" stopColor="#0e182c" />
        </linearGradient>
      </defs>
      <rect width="1440" height="760" fill="url(#ls-sky)" />
      <rect width="1440" height="760" fill="url(#ls-horizon)" />
      <g fill="#f4ecdc">
        {STARS.map((s, i) => <circle key={i} cx={s.x} cy={s.y} r={s.r} opacity={s.o} />)}
      </g>
      <path d={FAR} fill="url(#ls-far)" />
      <path d={FAR} fill="none" stroke="#f0c98a" strokeOpacity="0.28" strokeWidth="1.2" />
      <path d={MID} fill="url(#ls-mid)" />
      <path d={MID} fill="none" stroke="#e8b46c" strokeOpacity="0.16" strokeWidth="1" />
      <path d={NEAR} fill="#0a1324" />
    </svg>
  );
}
