import { expect, test, type Page } from "@playwright/test";

/** Rahii (D-024): one primary slot per screen, real-event driven, preference controls, reduced motion, lab blocked
 * in production, no overlap with planner fields on phones. API is mocked; fixture data is never shown to users. */

// D-039: Rahii is switched off by default (lib/features.ts). Rahii checks run only in a build with NEXT_PUBLIC_RAHII=on.
const RAHII = process.env.NEXT_PUBLIC_RAHII === "on";
test.skip(!RAHII, "Rahii is switched off (D-039)");

const SID = "00000000-0000-4000-8000-000000000001";

async function mockApi(page: Page) {
  // D-038: Rahii starts hidden; these checks are about a summoned Rahii.
  await page.addInitScript(() => { if (!localStorage.getItem("rahii:v1")) localStorage.setItem("rahii:v1", JSON.stringify({ hidden: false, hintSeen: true })); });
  await page.route(/\/api\/v1\//, async (route) => {
    const p = new URL(route.request().url()).pathname.replace("/api/v1", "");
    const m = route.request().method();
    const json = (body: unknown, status = 200) => route.fulfill({ status, contentType: "application/json", body: JSON.stringify(body) });
    if (p === "/healthz") return json({ status: "ok" });
    if (p === "/sessions" && m === "POST") return json({ session_id: SID, token: "t", demo_mode: true, auth: "token" }, 201);
    if (p.startsWith("/sessions/me")) return json({ session_id: SID, demo_mode: true, preferences: {}, auth: "token" });
    if (p === "/notifications") return json({ items: [], unread: 0 });
    if (p === "/journeys") return json([]);
    if (p === "/locations/search") return json({ items: [] });
    return json({ error: { code: "NOT_FOUND", message: "Not mocked", request_id: "e2e" } }, 404);
  });
}

test("home shows exactly one primary Rahii with a real line and a poke button", async ({ page }) => {
  await mockApi(page);
  // The line shows for ~6 s from hydration; the load event also waits for the hero photo, so do not wait for it.
  await page.goto("/", { waitUntil: "domcontentloaded" });
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  const primary = page.locator('[data-rahii="primary"]');
  await expect(primary).toHaveCount(1);
  await expect(primary).toHaveAttribute("data-rh-mood", "calm");
  // h1 and Rahii are server-rendered; the line appears only after hydration and the backend wake check (slow when cold)
  await expect(page.locator(".rahii-bubble")).toHaveCount(1, { timeout: 15_000 });
  const poke = page.getByRole("button", { name: /Rahii, your travel companion/ });
  await poke.click();
  await expect(primary).toHaveAttribute("data-rh-reaction", "happy");
});

test("hiding Rahii removes the character and bubble; speech off keeps it silent", async ({ page }) => {
  await mockApi(page);
  await page.goto("/");
  await expect(page.locator('[data-rahii="primary"]')).toHaveCount(1);
  const settings = page.getByRole("group", { name: /Rahii/ });
  await settings.getByLabel(/speech/i).uncheck();
  await expect(page.locator(".rahii-bubble")).toHaveCount(0);
  await settings.getByLabel(/show/i).uncheck();
  await expect(page.locator("[data-rahii]")).toHaveCount(0);
  await page.reload();
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expect(page.locator("[data-rahii]")).toHaveCount(0);
  await expect(page.locator("[data-rahii-hidden]").first()).toBeAttached();
});

test("reduced motion: no running animations on Rahii's parts", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await mockApi(page);
  await page.goto("/");
  await expect(page.locator('[data-rahii="primary"]')).toHaveCount(1);
  const running = await page.evaluate(() =>
    document.getAnimations().filter((a) => {
      const t = (a.effect as KeyframeEffect | null)?.target as Element | null;
      return a.playState === "running" && t?.closest("[data-rahii]") && (a as CSSAnimation).animationName !== undefined
        && Number(getComputedStyle(t).animationDuration.replace("s", "")) > 0.01;
    }).length);
  expect(running).toBe(0);
});

test("the Rahii lab is not served in production builds", async ({ page }) => {
  const res = await page.goto("/rahii-preview");
  expect(res?.status()).toBe(404);
});

test("phone: Rahii does not overlap the planner fields", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await mockApi(page);
  await page.goto("/");
  await expect(page.locator('[data-rahii="primary"]')).toHaveCount(1);
  const r = await page.locator('[data-rahii="primary"]').boundingBox();
  for (const name of [/from/i, /^to$/i]) {
    const f = page.getByRole("combobox", { name }).first();
    if (!(await f.count())) continue;
    const b = await f.boundingBox();
    if (!r || !b) continue;
    const overlap = r.x < b.x + b.width && b.x < r.x + r.width && r.y < b.y + b.height && b.y < r.y + r.height;
    expect(overlap, `Rahii overlaps ${name}`).toBe(false);
  }
  await page.screenshot({ path: "test-results/showcase/rahii-home-phone.png", fullPage: true });
});
