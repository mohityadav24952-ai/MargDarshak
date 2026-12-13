import { defineConfig } from "@playwright/test";

/** E2E (§13.3 P8). `e2e/smoke.spec.ts` mocks the API in the browser (no backend needed);
 * `e2e/live-stack.spec.ts` runs only with E2E_API_URL pointing at a running backend + Supabase test DB.
 * Uses the installed Google Chrome (channel "chrome") so no browser download is needed; set
 * PW_CHANNEL="" to use Playwright's bundled Chromium (`pnpm exec playwright install chromium`). */
const channel = process.env.PW_CHANNEL ?? "chrome";

export default defineConfig({
  testDir: "e2e",
  timeout: 60_000,
  retries: process.env.CI ? 1 : 0,
  use: { baseURL: "http://localhost:3100", ...(channel ? { channel } : {}), trace: "retain-on-failure" },
  webServer: {
    command: "pnpm exec next start -p 3100",
    url: "http://localhost:3100",
    reuseExistingServer: !process.env.CI,
    timeout: 120_000,
  },
});
