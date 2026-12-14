/** Drawn fallback scenery (no photo, no destination yet): layered hills and a low sun in the brand palette. */
export function Landscape() {
  return (
    <svg className="absolute inset-0 h-full w-full" viewBox="0 0 1440 720" preserveAspectRatio="xMidYMax slice" aria-hidden focusable="false">
      <rect width="1440" height="720" fill="#f3e8d3" />
      <circle cx="1080" cy="300" r="70" fill="#f1b76a" opacity="0.55" />
      <path d="M0 430 C 180 350 300 380 460 330 S 760 260 900 320 1180 250 1440 300 V720 H0Z" fill="#c9d3c2" opacity="0.7" />
      <path d="M0 500 C 220 430 380 470 560 420 S 900 380 1080 430 1300 400 1440 420 V720 H0Z" fill="#8fa898" opacity="0.65" />
      <path d="M0 580 C 260 520 420 560 640 520 S 1000 500 1200 540 1440 520 1440 520 V720 H0Z" fill="#4f7a6c" opacity="0.6" />
      <path d="M0 650 C 300 610 520 640 760 615 S 1200 600 1440 620 V720 H0Z" fill="#2f5d50" opacity="0.55" />
    </svg>
  );
}
