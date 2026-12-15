/** Compass rose for the home map (D-023): the brand's eight-point star inside a bezel with cardinal letters. North
 * is up, matching the map projection. Decorative. */
export function CompassRose({ className = "" }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 120 120" aria-hidden focusable="false">
      <circle cx="60" cy="60" r="38" fill="rgb(9 17 33 / 0.55)" stroke="#dcb76c" strokeOpacity="0.55" strokeWidth="1" />
      <circle cx="60" cy="60" r="33" fill="none" stroke="#dcb76c" strokeOpacity="0.25" strokeWidth="0.8" strokeDasharray="1 3.2" />
      <path d="M60 30 L62.4 57.6 L60 60 Z M90 60 L62.4 62.4 L60 60 Z M60 90 L57.6 62.4 L60 60 Z M30 60 L57.6 57.6 L60 60 Z" fill="#f6dfa6" />
      <path d="M60 30 L57.6 57.6 L60 60 Z M90 60 L62.4 57.6 L60 60 Z M60 90 L62.4 62.4 L60 60 Z M30 60 L57.6 62.4 L60 60 Z" fill="#b98d3a" />
      <path d="M60 42 L61.6 58.4 L78 60 L61.6 61.6 L60 78 L58.4 61.6 L42 60 L58.4 58.4 Z" fill="#a9812f" transform="rotate(45 60 60)" />
      <circle cx="60" cy="60" r="2.4" fill="#0a1324" stroke="#f6dfa6" />
      <g fill="#f0d9a8" fontFamily="var(--font-display)" fontSize="11" textAnchor="middle">
        <text x="60" y="15">N</text><text x="108" y="64">E</text><text x="60" y="113">S</text><text x="12" y="64">W</text>
      </g>
    </svg>
  );
}
