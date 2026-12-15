/** MargDarshak mark (D-023): an eight-point compass star, the guide's (margdarshak's) sign. Also used as the
 * badge on Rahii's hat. Decorative; the wordmark next to it carries the name. */
export function CompassMark({ size = 34, className = "" }: { size?: number; className?: string }) {
  return (
    <svg viewBox="0 0 48 48" width={size} height={size} className={className} aria-hidden focusable="false">
      <circle cx="24" cy="24" r="15" fill="none" stroke="#dcb76c" strokeOpacity="0.55" strokeWidth="1.2" />
      <path d="M24 2 L27.2 20.8 L46 24 L27.2 27.2 L24 46 L20.8 27.2 L2 24 L20.8 20.8 Z" fill="#dcb76c" />
      <path d="M24 2 L27.2 20.8 L24 24 Z M46 24 L27.2 27.2 L24 24 Z M24 46 L20.8 27.2 L24 24 Z M2 24 L20.8 20.8 L24 24 Z" fill="#f6dfa6" />
      <path d="M24 10 L25.6 22.4 L38 24 L25.6 25.6 L24 38 L22.4 25.6 L10 24 L22.4 22.4 Z" fill="#a9812f" transform="rotate(45 24 24)" />
      <circle cx="24" cy="24" r="2.4" fill="#0a1324" stroke="#f6dfa6" strokeWidth="1" />
    </svg>
  );
}
