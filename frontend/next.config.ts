import type { NextConfig } from "next";

const api = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
const supabase = process.env.NEXT_PUBLIC_SUPABASE_URL ?? "";
const dev = process.env.NODE_ENV !== "production";

// §13.1 browser hardening: scripts from self, API + Supabase origins in connect-src, no framing.
const csp = [
  "default-src 'self'",
  // 'wasm-unsafe-eval': WebAssembly compile only (meshopt decoder for compressed 3D companions, D-019); JS eval stays blocked.
  `script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval'${dev ? " 'unsafe-eval'" : ""}`,
  "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
  "font-src 'self' https://fonts.gstatic.com",
  "img-src 'self' data: https://upload.wikimedia.org https://thumb.wikimedia.org https://*.googleusercontent.com https://*.gstatic.com",
  `connect-src 'self' ${api} ${supabase}`.trim(),
  "frame-ancestors 'none'",
  "base-uri 'self'",
  "form-action 'self'",
].join("; ");

const config: NextConfig = {
  reactStrictMode: true,
  // Local verification builds use NEXT_DIST_DIR=.next-verify so they never overwrite a running dev server's .next.
  distDir: process.env.NEXT_DIST_DIR || ".next",
  poweredByHeader: false,
  // Next 15: `false` hides the floating "N" dev-tools badge (development only; build errors still show an overlay).
  devIndicators: false,
  // Content JSON lives in ../resources/content (D-017), shared with docs and tests.
  experimental: { externalDir: true },
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "Content-Security-Policy", value: csp },
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          { key: "X-Frame-Options", value: "DENY" },
        ],
      },
    ];
  },
};

export default config;
