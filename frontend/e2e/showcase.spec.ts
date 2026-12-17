import { expect, test, type Page } from "@playwright/test";
import { readFileSync } from "node:fs";
import { join } from "node:path";

/** Visual walkthrough with a mocked API (no backend/DB needed). Backdrop fixtures were produced by the real
 * selection engine over the real seed (e2e/fixtures/backdrops.json); photos load from Wikimedia Commons.
 * City coordinates come from backend/data/seeds/cities.csv. The single route option is TEST FIXTURE data and is
 * marked contains_simulated/SIMULATED, so the UI shows it as demo inventory, never as a real fare.
 * Screenshots go to test-results/showcase/. */

const SID = "00000000-0000-4000-8000-000000000001";
const SS = "00000000-0000-4000-8000-0000000000aa";
const RUN = "00000000-0000-4000-8000-0000000000bb";
const backdrops = JSON.parse(readFileSync(join(__dirname, "fixtures", "backdrops.json"), "utf-8")) as Record<string, unknown>;
type City = { id: string; name: string };
const cities: Record<string, City> = Object.fromEntries(
  readFileSync(join(__dirname, "..", "..", "backend", "data", "seeds", "cities.csv"), "utf-8")
    .split(/\r?\n/).slice(1).filter(Boolean)
    .map((l) => l.split(","))
    .map(([id, name, state, lat, lon]) => [id, { id, kind: "city", name, state, lat: Number(lat), lon: Number(lon), city_id: null, city_name: name, members: [] }]),
);

const simTag = { label: "SIMULATED", note: "Test fixture" };
const leg = (seq: number, mode: string, from: string, to: string, dep: string, arr: string, min: number, name: string) => ({
  seq, mode, from_loc: from, to_loc: to, from_city: from, to_city: to, depart_at: dep, arrive_at: arr, duration_min: min,
  service_name: name, summary: name, option_ref: `x${seq}`, offer_provider_id: "sim", booking_mode: "SIMULATED", is_simulated: true,
  flexible_timing: false, overnight: false, classes: [], price: { min_minor: 300000, max_minor: 300000, currency: "INR", basis: "fixed" },
  provenance: { schedule: simTag, price: simTag, availability: simTag, booking: simTag }, attributes: {},
});
const option = {
  id: "opt-1", rank: 1, label: "recommended", contains_simulated: true, provenance_summary: "SIMULATED", risk_level: "SAFE",
  depart_at: "2026-12-21T06:10:00+05:30", arrive_at: "2026-12-21T14:40:00+05:30", duration_min: 510, transfers: 1,
  cost: { min_minor: 900000, max_minor: 900000, currency: "INR", basis: "fixed" },
  legs: [
    leg(1, "TRAIN", "city:dehradun", "city:delhi", "2026-12-21T06:10:00+05:30", "2026-12-21T11:55:00+05:30", 345, "Demo train"),
    leg(2, "FLIGHT", "city:delhi", "city:bengaluru", "2026-12-21T14:00:00+05:30", "2026-12-21T16:50:00+05:30", 170, "Demo flight"),
  ],
  connections: [{ hub: "city:delhi", gap_min: 125, required_buffer_min: 150, transfer_min: 75, margin_min: 125, risk: "SAFE",
    transfer_provenance: "ESTIMATED", overnight_layover: false }],
  reasons: [{ code: "CONTAINS_SIMULATED_LEG", params: {} }], last_mile: [], is_demo: true, arrive_city_centre_at: null,
};
const progress = [
  { mode: "TRAIN", segment: "city:dehradun>city:delhi@2026-12-21", state: "done", count: 4, simulated_count: 0, provenance: "STATIC", notes: [] },
  { mode: "FLIGHT", segment: "city:delhi>city:bengaluru@2026-12-21", state: "done", count: 0, simulated_count: 3, provenance: "SIMULATED", notes: [] },
  { mode: "BUS", segment: "city:dehradun>city:delhi@2026-12-21", state: "running", count: 0, simulated_count: 0, provenance: null, notes: [] },
];

async function mockApi(page: Page, runStatus: "running" | "completed") {
  // D-038: Rahii starts hidden; these checks are about a summoned Rahii.
  await page.addInitScript(() => { if (!localStorage.getItem("rahii:v1")) localStorage.setItem("rahii:v1", JSON.stringify({ hidden: false, hintSeen: true })); });
  await page.route(/\/api\/v1\//, async (route) => {
    const url = new URL(route.request().url());
    const p = url.pathname.replace("/api/v1", "");
    const m = route.request().method();
    const json = (body: unknown, status = 200) => route.fulfill({ status, contentType: "application/json", body: JSON.stringify(body) });
    if (p === "/healthz") return json({ status: "ok" });
    if (p === "/sessions" && m === "POST") return json({ session_id: SID, token: "t", demo_mode: true, auth: "token" }, 201);
    if (p === "/sessions/me") return json({ session_id: SID, demo_mode: true, preferences: {}, auth: "token" });
    if (p === "/notifications") return json({ items: [], unread: 0 });
    if (p === "/locations/search") {
      const q = (url.searchParams.get("q") ?? "").toLowerCase();
      return json({ items: Object.values(cities).filter((c) => String(c.name).toLowerCase().startsWith(q)).slice(0, 6) });
    }
    if (p.startsWith("/locations/")) return json(cities[decodeURIComponent(p.slice(11))] ?? {}, cities[decodeURIComponent(p.slice(11))] ? 200 : 404);
    if (p === "/heritage/backdrops") return json(backdrops[url.searchParams.get("destination_id") ?? ""] ?? { destination_id: "", destination_name: "", items: [] });
    if (p === `/planner/sessions/${SS}`)
      return json({
        id: SS, is_demo: true, trip_direction: "one_way", latest_run_id: RUN,
        state: { status: "ready", missing_fields: [], conflicts: [], requirements: {
          origin_id: "city:dehradun", destination_id: "city:bengaluru", depart_date: "2026-12-21", passengers: { adults: 1, children: 0 }, budget_max_minor: 1500000 } },
      });
    if (p === `/planner/runs/${RUN}` || p.includes(RUN))
      return json({ id: RUN, status: runStatus, progress: runStatus === "running" ? progress : progress.map((x) => ({ ...x, state: "done" })),
        options: runStatus === "completed" ? [option] : [], interrupted: false, error: null, explanation: null });
    if (p === "/options/opt-1") return json(option);
    if (p === "/hotels/search")
      return json({ city_id: "city:bengaluru", check_in: "2026-12-21", check_out: "2026-12-22", is_demo: true, attribution: "", properties: [], note: null });
    return json({ error: { code: "NOT_FOUND", message: "Not mocked", request_id: "e2e" } }, 404);
  });
}

const shot = (page: Page, name: string) => page.screenshot({ path: `test-results/showcase/${name}.png`, fullPage: false });

for (const vp of [{ name: "desktop", width: 1440, height: 900 }, { name: "mobile", width: 390, height: 844 }]) {
  test(`home: planner, companion, backdrop for the chosen destination (${vp.name})`, async ({ page }) => {
    await page.setViewportSize(vp);
    await mockApi(page, "completed");
    await page.goto("/");
    await expect(page.getByRole("heading", { level: 1 })).toContainText(/India is waiting/i);
    if (process.env.NEXT_PUBLIC_RAHII === "on") await expect(page.locator("[data-companion]").first()).toBeVisible(); // D-039
    await expect(page.getByRole("heading", { name: "Explore India" })).toBeVisible();
    await shot(page, `01-home-${vp.name}`);

    for (const [label, q, pick] of [["From", "Dehr", "Dehradun"], ["To", "Beng", "Bengaluru"]] as const) {
      const box = page.getByRole("combobox", { name: label });
      await box.fill(q);
      await page.getByRole("option", { name: new RegExp(pick) }).first().click();
    }
    await expect(page.getByRole("heading", { level: 1 })).toContainText(/Dehradun.*Bengaluru/i);
    const bd = page.getByTestId("heritage-backdrop");
    await expect(bd).toHaveAttribute("data-site", /asi:/, { timeout: 30_000 });
    await expect(page.locator(".backdrop-caption")).toContainText("A glimpse of your destination");
    await expect(page.getByRole("button", { name: /Photo by .+ Show photo details/ })).toBeVisible();
    await page.waitForTimeout(1500);
    await shot(page, `02-home-route-${vp.name}`);
    await page.getByRole("button", { name: /Show photo details/ }).click();
    await expect(page.getByRole("dialog", { name: "Photo details" })).toContainText("Wikimedia Commons");
    await shot(page, `03-photo-credit-${vp.name}`);
  });
}

test("plan: agent activity from the run, route header, map", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await mockApi(page, "running");
  await page.goto(`/plan/${SS}?run=${RUN}`);
  await expect(page.getByRole("heading", { level: 1 })).toContainText(/Dehradun/i);
  await expect(page.getByRole("region", { name: "Planning your journey" })).toContainText(/route segments checked/);
  await page.waitForTimeout(1500);
  await shot(page, "04-plan-running");
});

test("plan: completed run, simulated option labelled, map draws the legs", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await mockApi(page, "completed");
  await page.goto(`/plan/${SS}?run=${RUN}`);
  await expect(page.getByText("Demo inventory, not real buses")).toBeVisible();
  await expect(page.getByRole("img", { name: /Flight: Delhi to Bengaluru/ })).toBeAttached();
  await page.waitForTimeout(1500);
  await shot(page, "05-plan-results");
  await page.locator(".route-card").first().screenshot({ path: "test-results/showcase/05b-route-card.png" });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.locator(".route-card").first().scrollIntoViewIfNeeded();
  await page.locator(".route-card").first().screenshot({ path: "test-results/showcase/05c-route-card-mobile.png" });
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.getByRole("radio", { name: "All India" }).click();
  await page.waitForTimeout(600);
  await page.locator(".route-map").screenshot({ path: "test-results/showcase/06-map-all-india.png" });
});

test("option detail: itinerary rail, change, summary and booking step", async ({ page }) => {
  for (const vp of [{ name: "desktop", width: 1440, height: 900 }, { name: "mobile", width: 390, height: 844 }]) {
    await page.setViewportSize(vp);
    await mockApi(page, "completed");
    await page.goto(`/plan/${SS}/option/opt-1`);
    await expect(page.getByRole("heading", { level: 1 })).toContainText(/Dehradun.*Bengaluru/);
    await expect(page.getByRole("list", { name: "Journey legs" })).toContainText("Change at Delhi");
    await expect(page.getByRole("button", { name: "Continue to demo booking" })).toBeVisible();
    await page.waitForTimeout(800);
    await page.screenshot({ path: `test-results/showcase/08-option-${vp.name}.png`, fullPage: true });
  }
});
