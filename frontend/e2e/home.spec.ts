import { expect, test, type Page } from "@playwright/test";

// Home redesign (D-033): two intentional Rahii appearances, destination prefill, full catalogue, no overflow.
async function mockApi(page: Page) {
  await page.route(/\/api\/v1\//, async (route) => {
    const url = new URL(route.request().url());
    const p = url.pathname.replace("/api/v1", "");
    const json = (body: unknown, status = 200) => route.fulfill({ status, contentType: "application/json", body: JSON.stringify(body) });
    if (p === "/healthz") return json({ status: "ok" });
    if (p === "/sessions") return json({ session_id: "s", token: "t", demo_mode: true, auth: "token" }, 201);
    if (p === "/sessions/me") return json({ session_id: "s", demo_mode: true, preferences: {}, auth: "token" });
    if (p === "/notifications") return json({ items: [], unread: 0 });
    if (p === "/locations/search") return json({ items: [{ id: "city:delhi", kind: "city", name: "Delhi", state: "Delhi", city_id: null, city_name: null, code: null }] });
    if (p === "/heritage/backdrops") return json({ destination_id: "", destination_name: "", items: [] });
    return json({ error: { code: "NOT_FOUND", message: "Not mocked", request_id: "e2e" } }, 404);
  });
}

// D-039: Rahii is switched off by default (lib/features.ts). Rahii checks run only in a build with NEXT_PUBLIC_RAHII=on.
const RAHII = process.env.NEXT_PUBLIC_RAHII === "on";

const noOverflow = async (page: Page) => {
  expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0);
  // html clips overflow-x, so also look for anything drawn past the right edge (the photo layer is meant to bleed)
  const wide = await page.evaluate(() => [...document.querySelectorAll("body *")]
    .filter((e) => !e.closest(".landing-sky, .sr-only, details:not([open]) > :not(summary)") && e.getBoundingClientRect().width > 0 && e.getBoundingClientRect().right > window.innerWidth + 1)
    .slice(0, 5).map((e) => `${e.tagName}.${(e as HTMLElement).className}`.slice(0, 80)));
  expect(wide).toEqual([]);
};

for (const vp of [{ name: "desktop", width: 1440, height: 900 }, { name: "mobile", width: 390, height: 844 }, { name: "small", width: 360, height: 780 }]) {
  test(`home: hero, planner, explore, Rahii twice (${vp.name})`, async ({ page }) => {
    await page.setViewportSize(vp);
    await mockApi(page);
    // D-038: Rahii starts hidden; these checks are about a summoned Rahii.
    await page.addInitScript(() => { if (!localStorage.getItem("rahii:v1")) localStorage.setItem("rahii:v1", JSON.stringify({ hidden: false, hintSeen: true })); });
    await page.goto("/");
    await expect(page.getByRole("heading", { level: 1 })).toContainText("India is waiting.");
    await expect(page.getByRole("heading", { name: "Plan your journey" })).toBeVisible();
    await expect(page.getByRole("button", { name: /Explore Journeys/ })).toBeVisible();
    // one primary (speaking) Rahii and one quiet signature drawing when Rahii is on; none at all when off
    await expect(page.locator('[data-rahii="primary"]')).toHaveCount(RAHII ? 1 : 0);
    await expect(page.locator('[data-rahii="signature"]')).toHaveCount(RAHII ? 1 : 0);
    await expect(page.locator("[data-companion]")).toHaveCount(RAHII ? 2 : 0);
    await expect(page.locator(".explore .dest-card")).toHaveCount(8);
    await noOverflow(page);
    await page.waitForTimeout(1200);
    await page.screenshot({ path: `test-results/home/home-${vp.name}.png`, fullPage: false });
    // lazy cards load once scrolled to
    for (const card of await page.locator(".dest-card img").all()) await card.scrollIntoViewIfNeeded();
    await page.waitForFunction(() => [...document.querySelectorAll<HTMLImageElement>(".dest-card img")].every((i) => i.complete && i.naturalWidth > 0), null, { timeout: 30_000 });
    await page.screenshot({ path: `test-results/home/home-full-${vp.name}.png`, fullPage: true });
  });
}

test("home: a destination card prefills the planner and says when it uses the nearest covered city", async ({ page }) => {
  await mockApi(page);
  await page.goto("/");
  await page.getByRole("button", { name: "Plan a trip to Manali, Himachal Pradesh" }).click();
  await expect(page.getByRole("combobox", { name: "To" })).toHaveValue("Shimla");
  await expect(page.locator(".landing-note")).toContainText("doesn't plan to Manali yet");
  await expect(page.locator(".landing-note")).toContainText("about 86 km");
  await page.getByRole("button", { name: "Plan a trip to Udaipur, Rajasthan" }).click();
  await expect(page.getByRole("combobox", { name: "To" })).toHaveValue("Udaipur");
  await expect(page.locator(".landing-note")).toContainText("Destination set to Udaipur");
  // the rest of the planner still works: origin autocomplete
  const from = page.getByRole("combobox", { name: "From" });
  await from.fill("Del");
  await page.getByRole("option", { name: /Delhi/ }).first().click();
  await expect(from).toHaveValue("Delhi");
});

test("destinations: all 20, working filters, a card opens the planner with the place set", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await mockApi(page);
  await page.goto("/");
  await page.getByRole("link", { name: /View all 20 destinations/ }).click();
  await expect(page).toHaveURL(/\/destinations$/);
  await expect(page.locator(".dest-card")).toHaveCount(20);
  await page.getByRole("button", { name: "Beaches" }).click();
  await expect(page.getByRole("button", { name: "Beaches" })).toHaveAttribute("aria-pressed", "true");
  const n = await page.locator(".dest-card").count();
  expect(n).toBeGreaterThan(0);
  expect(n).toBeLessThan(20);
  await expect(page.locator(".dest-count")).toContainText(`${n} of 20`);
  await page.screenshot({ path: "test-results/home/destinations-beaches.png", fullPage: true });
  await page.getByRole("button", { name: "All" }).click();
  const search = page.getByRole("searchbox", { name: "Search destinations" });
  await search.fill("kerala");
  await expect(page.locator(".dest-card")).toHaveCount(2);
  await search.fill("zzz");
  await expect(page.getByText("No destination matches that.")).toBeVisible();
  await page.getByRole("button", { name: "Clear search and filters" }).click();
  await expect(page.locator(".dest-card")).toHaveCount(20);
  // card → detail page → planner with the place set
  await page.getByRole("link", { name: "Goa, Goa: see the destination" }).click();
  await expect(page).toHaveURL(/\/destinations\/goa$/);
  await expect(page.getByRole("heading", { level: 1, name: "Goa" })).toBeVisible();
  await expect(page.locator(".place-img")).toHaveJSProperty("complete", true);
  await page.screenshot({ path: "test-results/home/destination-goa.png", fullPage: true });
  await page.getByRole("link", { name: /Plan a journey to Goa/ }).click();
  await expect(page).toHaveURL(/\/\?to=goa$/);
  await expect(page.getByRole("combobox", { name: "To" })).toHaveValue("Goa");
});

// ---------- Rahii summon (D-038), only when Rahii is switched on ----------
for (const vp of [{ name: "desktop", width: 1440, height: 900 }, { name: "mobile", width: 390, height: 844 }]) {
  test(`Rahii is hidden on a first visit; the invitation summons Rahii into the hero (${vp.name})`, async ({ page }) => {
    test.skip(!RAHII, "Rahii is switched off (D-039)");
    await page.setViewportSize(vp);
    await mockApi(page);
    await page.goto("/");
    await expect(page.getByRole("heading", { level: 1 })).toContainText("India is waiting.");
    const invite = page.getByTestId("rahii-invite");
    await expect(invite).toBeVisible();
    await expect(page.locator("[data-companion]")).toHaveCount(0);
    await noOverflow(page);
    // the invitation never covers the planner
    const ib = (await invite.boundingBox())!;
    const pb = (await page.locator(".landing-planner").boundingBox())!;
    expect(ib.y + ib.height <= pb.y || ib.y >= pb.y + pb.height || ib.x + ib.width <= pb.x || ib.x >= pb.x + pb.width).toBe(true);
    await page.screenshot({ path: `test-results/home/rahii-off-${vp.name}.png` });
    await invite.getByRole("button", { name: "Meet Rahii" }).click();
    await expect(page.getByTestId("rahii-invite")).toHaveCount(0);
    await expect(page.locator('[data-rahii="primary"]')).toHaveCount(1);
    await expect(page.locator('[data-rahii="signature"]')).toHaveCount(1);
    await page.waitForTimeout(1200);
    await page.screenshot({ path: `test-results/home/rahii-on-${vp.name}.png` });
    await page.reload();
    await expect(page.locator('[data-rahii="primary"]')).toHaveCount(1);
    await noOverflow(page);
  });
}

test("the scroll hint appears once, points back to the invitation, and never again", async ({ page }) => {
  test.skip(!RAHII, "Rahii is switched off (D-039)");
  await page.setViewportSize({ width: 1440, height: 900 });
  await mockApi(page);
  await page.goto("/");
  await expect(page.getByTestId("rahii-invite")).toBeVisible();
  await page.mouse.wheel(0, 900);
  const hint = page.getByTestId("rahii-hint");
  await expect(hint).toContainText("Your travel companion is waiting here.");
  await page.screenshot({ path: "test-results/home/rahii-hint.png" });
  await hint.getByRole("button", { name: /waiting here/ }).click();
  await expect(hint).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Meet Rahii" }).first()).toBeFocused();
  await page.reload();
  await page.mouse.wheel(0, 900);
  await page.waitForTimeout(800);
  await expect(page.getByTestId("rahii-hint")).toHaveCount(0);
});

test("outfit setting: a manual outfit sticks after refresh; Automatic returns to the page outfit", async ({ page }) => {
  test.skip(!RAHII, "Rahii is switched off (D-039)");
  await mockApi(page);
  await page.addInitScript(() => { if (!localStorage.getItem("rahii:v1")) localStorage.setItem("rahii:v1", JSON.stringify({ hidden: false, hintSeen: true })); });
  await page.goto("/");
  await expect(page.locator('[data-rahii="primary"]')).toHaveAttribute("data-rh-outfit", "explorer");
  const outfit = page.getByRole("group", { name: /Rahii/ }).getByLabel("Outfit");
  await outfit.selectOption("mountain");
  await expect(page.locator('[data-rahii="primary"]')).toHaveAttribute("data-rh-outfit", "mountain");
  await page.reload();
  await expect(page.locator('[data-rahii="primary"]')).toHaveAttribute("data-rh-outfit", "mountain");
  await page.getByRole("group", { name: /Rahii/ }).getByLabel("Outfit").selectOption("auto");
  await expect(page.locator('[data-rahii="primary"]')).toHaveAttribute("data-rh-outfit", "explorer");
});

test("Rahii switched off: no character, invitation, hint, bubble, settings or empty slot anywhere", async ({ page }) => {
  test.skip(RAHII, "only for the default build where Rahii is off");
  await page.setViewportSize({ width: 1440, height: 900 });
  await mockApi(page);
  for (const url of ["/", "/about", "/journeys"]) {
    await page.goto(url);
    await expect(page.locator("main, #main, body").first()).toBeVisible();
    await page.mouse.wheel(0, 900);
    await page.waitForTimeout(500);
    for (const sel of ["[data-rahii]", "[data-companion]", "[data-rahii-hidden]", ".rahii-invite", ".rahii-hint", ".rahii-bubble", ".companion-card", ".landing-rahii", ".rahii-settings"])
      await expect(page.locator(sel), `${sel} on ${url}`).toHaveCount(0);
    await expect(page.getByText(/Meet Rahii|travel companion is waiting/i)).toHaveCount(0);
  }
  await page.goto("/");
  await noOverflow(page);
});
