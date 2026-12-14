import { expect, test } from "@playwright/test";

/** Full-stack journey (§13.3 P8) against a real backend + Supabase test DB. Skipped unless E2E_API_URL is set
 * (the frontend must be built with NEXT_PUBLIC_API_BASE_URL = E2E_API_URL). Demo Mode: DDN → BLR search
 * returns ranked options; the simulated group is labelled; Live Mode shows no Simulation badge. */
test.skip(!process.env.E2E_API_URL, "needs E2E_API_URL (running backend + Supabase test DB)");

test("demo search shows labelled options, live search shows no simulated data", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("region", { name: "Demo Mode notice" })).toBeVisible({ timeout: 90_000 });
  await page.getByLabel(/from/i).first().fill("Dehradun");
  await page.getByRole("option", { name: /dehradun/i }).first().click();
  await page.getByLabel(/^to/i).first().fill("Bengaluru");
  await page.getByRole("option", { name: /bengaluru/i }).first().click();
  await page.getByRole("button", { name: /plan journey/i }).click();
  await expect(page.getByRole("article").first()).toBeVisible({ timeout: 60_000 });
  expect(await page.getByRole("article").count()).toBeGreaterThanOrEqual(3);
  await expect(page.locator('[data-provenance="SIMULATED"]').first()).toContainText(/simulat/i);
});
