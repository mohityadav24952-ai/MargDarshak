/** The rock outcrop Rahii stands on in the home hero (D-023): warm-lit top face, shadowed front, a few grass tufts.
 * Static SVG, decorative only. The flat top sits at y≈40 of the viewBox so the companion can stand on it. */
export function Ledge({ className = "" }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 420 200" preserveAspectRatio="xMidYMin meet" aria-hidden focusable="false">
      <defs>
        <linearGradient id="ledge-top" x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" stopColor="#6d5236" />
          <stop offset="0.55" stopColor="#a57a48" />
          <stop offset="1" stopColor="#d6a463" />
        </linearGradient>
        <linearGradient id="ledge-face" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#4a3622" />
          <stop offset="0.5" stopColor="#2a1f16" />
          <stop offset="1" stopColor="#0a1324" />
        </linearGradient>
      </defs>
      <path d="M0 58 C 40 44, 90 38, 150 40 S 290 36, 350 46 C 380 52, 404 62, 420 80 L420 200 L0 200 Z" fill="url(#ledge-face)" />
      <path d="M0 58 C 40 44, 90 38, 150 40 S 290 36, 350 46 C 380 52, 404 62, 420 80 C 380 70, 330 64, 260 66 S 120 70, 60 74 C 34 76, 14 70, 0 70 Z"
        fill="url(#ledge-top)" />
      <path d="M40 48 C 90 38, 200 36, 300 40 C 340 42, 380 52, 410 70" fill="none" stroke="#f3cd8a" strokeOpacity="0.55" strokeWidth="1.6" />
      <g stroke="#1c140c" strokeOpacity="0.55" strokeWidth="1.4" fill="none" strokeLinecap="round">
        <path d="M120 74 l8 26 l-6 22" /><path d="M250 70 l-4 30 l10 26" /><path d="M330 68 l6 18" /><path d="M70 76 l-6 30" />
      </g>
      <g fill="none" strokeLinecap="round">
        <path d="M8 60 q4 -14 2 -24 M14 60 q2 -12 8 -20 M20 62 q-2 -10 4 -16" stroke="#4f6a35" strokeWidth="2.2" />
        <path d="M384 58 q2 -12 -2 -20 M392 62 q4 -10 10 -14" stroke="#5c7a3c" strokeWidth="2" />
      </g>
    </svg>
  );
}
