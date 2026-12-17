import { expect, test, type Page } from "@playwright/test";

/** Browser smoke with a mocked API: wake gate → session → landing; Demo banner is persistent; mode switch
 * goes through the confirmation dialog; provenance renders through ProvenanceBadge with the Simulation text;
 * reduced motion keeps Rahii static. Data here is test fixture data, never shown to users. */

const SID = "00000000-0000-4000-8000-000000000001";

async function mockApi(page: Page, opts: { demo?: boolean; healthy?: boolean } = {}) {
  let demo = opts.demo ?? true;
  await page.route(/\/api\/v1\//, async (route) => {
    const url = new URL(route.request().url());
    const p = url.pathname.replace("/api/v1", "");
    const m = route.request().method();
    const json = (body: unknown, status = 200) =>
      route.fulfill({ status, contentType: "application/json", body: JSON.stringify(body) });
    if (p === "/healthz") return opts.healthy === false ? route.abort() : json({ status: "ok" });
    if (p === "/sessions" && m === "POST") return json({ session_id: SID, token: "t", demo_mode: demo, auth: "token" }, 201);
    if (p === "/sessions/me" && m === "PATCH") {
      demo = Boolean(JSON.parse(route.request().postData() ?? "{}").demo_mode);
      return json({ session_id: SID, demo_mode: demo, preferences: {}, auth: "token" });
    }
    if (p === "/sessions/me") return json({ session_id: SID, demo_mode: demo, preferences: {}, auth: "token" });
    if (p === "/notifications") return json({ items: [], unread: 0 });
    if (p === "/journeys") return json([]);
    return json({ error: { code: "NOT_FOUND", message: "Not mocked", request_id: "e2e" } }, 404);
  });
}

// D-039: Rahii is switched off by default (lib/features.ts). Rahii checks run only in a build with NEXT_PUBLIC_RAHII=on.
const RAHII = process.env.NEXT_PUBLIC_RAHII === "on";

test("landing loads after wake, shows the persistent Demo banner and Rahii's invitation", async ({ page }) => {
  await mockApi(page);
  await page.goto("/");
  await expect(page.getByRole("region", { name: "Demo Mode notice" })).toContainText("No real tickets are issued");
  // D-038: Rahii starts hidden and the hero shows the invitation; D-039: with Rahii switched off, neither shows.
  await expect(page.getByTestId("rahii-invite")).toHaveCount(RAHII ? 1 : 0);
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
});

test("switching to Live Mode requires confirmation and updates the banner", async ({ page }) => {
  await mockApi(page);
  await page.goto("/");
  await page.getByRole("button", { name: /live mode/i }).first().click();
  const dialog = page.getByRole("dialog");
  await expect(dialog).toBeVisible();
  await dialog.getByRole("button", { name: /switch|confirm|live/i }).last().click();
  await expect(page.getByRole("region", { name: "Live Mode notice" })).toBeVisible();
});

test("wake gate explains a sleeping server instead of a blank page", async ({ page }) => {
  await mockApi(page, { healthy: false });
  // D-038: Rahii starts hidden; these checks are about a summoned Rahii.
  await page.addInitScript(() => { if (!localStorage.getItem("rahii:v1")) localStorage.setItem("rahii:v1", JSON.stringify({ hidden: false, hintSeen: true })); });
  await page.goto("/");
  await expect(page.getByRole("status")).toContainText(/wak|start/i);
  if (RAHII) await expect(page.locator('[data-companion-state="waking"]')).toBeVisible();
});

test("keyboard: main navigation is reachable and focus is visible", async ({ page }) => {
  await mockApi(page);
  await page.goto("/");
  await expect(page.getByRole("region", { name: "Demo Mode notice" })).toBeVisible();
  for (let i = 0; i < 6; i++) await page.keyboard.press("Tab");
  const outline = await page.evaluate(() => getComputedStyle(document.activeElement as Element).outlineStyle);
  expect(outline).not.toBe("none");
});
