import { expect, test, type Page } from "@playwright/test";
import { readFileSync } from "node:fs";
import { join } from "node:path";

/** Cinematic stages 6–11 with a mocked API (no backend/DB). All journey data below is TEST FIXTURE data in Demo
 * Mode, labelled SIMULATED, shaped like the OpenAPI schemas (JourneyOut, EventOut, RecoveryOut). City coordinates
 * come from backend/data/seeds/cities.csv. Screenshots go to test-results/showcase/. */

const SID = "00000000-0000-4000-8000-000000000001";
const J1 = "00000000-0000-4000-8000-0000000000c1";
const CASE = "00000000-0000-4000-8000-0000000000d1";
const cities: Record<string, unknown> = Object.fromEntries(
  readFileSync(join(__dirname, "..", "..", "backend", "data", "seeds", "cities.csv"), "utf-8")
    .split(/\r?\n/).slice(1).filter(Boolean)
    .map((l) => l.split(","))
    .map(([id, name, state, lat, lon]) => [id, { id, kind: "city", name, state, lat: Number(lat), lon: Number(lon), city_id: null, city_name: name, members: [] }]),
);

const simTag = { label: "SIMULATED", note: "Test fixture" };
const prov = { schedule: simTag, price: simTag, availability: simTag, booking: simTag };
const day = (h: number, d = 21) => `2026-12-${d}T${String(h).padStart(2, "0")}:00:00+05:30`;
const leg = (seq: number, mode: string, from: string, to: string, dep: string, arr: string, status: string, booked: boolean) => ({
  id: `leg-${seq}`, seq, kind: "transport", mode, status, booking_mode: "SIMULATED", offer_provider_id: "sim",
  service_name: `Demo ${mode.toLowerCase()} ${seq}`, from_location_id: from, to_location_id: to, from_city: from, to_city: to,
  depart_at: dep, arrive_at: arr, price_min_minor: 300000, price_max_minor: 300000, provenance: prov, handoff_url: null,
  is_active: true, replaced_by_leg_id: null, is_simulated: true, version: 1,
  actions: status === "CONFIRMED" ? ["cancel"] : [],
  active_booking: booked
    ? { id: `b-${seq}`, status: "CONFIRMED", supplier_ref: `SIM-${seq}0${seq}`, amount_minor: 300000, attempt_no: 1, confirmation_source: "SIMULATED",
        is_demo_booking: true, executor_provider_id: "sim_supplier", confirmed_at: dep, cancelled_at: null, price_basis: {} }
    : null,
});

const journey = {
  id: J1, is_demo: true, title: "Dehradun to Bengaluru", status: "RECOVERING", version: 3,
  origin_id: "city:dehradun", destination_id: "city:bengaluru", start_at: day(6), end_at: day(17),
  passengers: 1, parent_journey_id: null, source_option_id: "opt-1", created_at: day(1, 15),
  travellers_complete: true, travellers: [{ idx: 0, traveller_type: "adult", has_name: true }], dependencies: [], active_saga: null,
  open_recovery_case_id: CASE, pending_approvals: [], can_book_all: false,
  legs: [
    leg(1, "TRAIN", "city:dehradun", "city:delhi", day(6), day(12), "CONFIRMED", true),
    leg(2, "FLIGHT", "city:delhi", "city:bengaluru", day(14), day(17), "DISRUPTED", true),
  ],
};
const events = {
  next_after: 2,
  events: [
    { id: 1, type: "BOOK_CONFIRMED", actor: "simulator", leg_id: "leg-1", booking_id: "b-1", saga_id: null, from_status: "PROCESSING", to_status: "CONFIRMED", payload: {}, created_at: day(9, 15) },
    { id: 2, type: "LEG_DISRUPTED", actor: "demo_injector", leg_id: "leg-2", booking_id: "b-2", saga_id: null, from_status: "CONFIRMED", to_status: "DISRUPTED", payload: { reason: "flight cancelled by the operator" }, created_at: day(10, 15) },
  ],
};
const recovery = {
  id: CASE, journey_id: J1, is_demo: true, status: "OPTIONS_READY", options_generated_at: day(10, 15),
  trigger: { type: "DISRUPTED", leg_seq: 2, reason: "flight cancelled by the operator", at: day(10, 15) },
  recommended_option_id: "r1", explanation: null, chosen_option_id: null, approval_id: null, saga_id: null,
  options: [
    { id: "r1", kind: "REBOOK_LEG", title: "Take Demo flight 7 at 16:30", recommended: true, requires_approval: false,
      changes: [{ action: "REPLACE_LEG", leg_seq: 2, offer_snapshot: { service_name: "Demo flight 7", depart_at: day(16) } }],
      cost_delta_minor: 45000, fees_minor: 0, arrival_change_min: 150, feasibility: { risk_level: "SAFE", margin_min: 240 },
      provenance_summary: "SIMULATED", contains_simulated: true, booking: "simulated" },
    { id: "r3", kind: "CANCEL_ALL", title: "Cancel the whole trip", recommended: false, requires_approval: true,
      changes: [{ action: "CANCEL_BOOKING", leg_seq: 1 }], cost_delta_minor: null, fees_minor: 6000, arrival_change_min: null,
      feasibility: { risk_level: null, margin_min: null }, provenance_summary: "SIMULATED", contains_simulated: true, booking: "cancel" },
  ],
};

// GET /journeys/{id}/calendar (D-027): the confirmed demo leg is an event; the disrupted leg is left out.
const calendar = {
  journey_id: J1, is_demo: true, all_confirmed: false, reminder_choices: [15, 30, 60, 120, 180, 360, 1440, 2880], default_reminders: [180, 1440],
  events: [{
    leg_id: "leg-1", seq: 1, mode: "TRAIN", title: "[Demo] Train Demo train 1: city:dehradun to city:delhi", start: day(6), end: day(12),
    location: "Dehradun", details: "Demo Mode: simulated booking. No ticket was issued.", overnight: false, is_demo_booking: true,
    booking_ref: "SIM-101", google_url: "https://calendar.google.com/calendar/render?action=TEMPLATE&text=Demo",
  }],
  left_out: [{ leg_id: "leg-2", seq: 2, title: "Demo flight 2, city:delhi to city:bengaluru", reason: "This leg needs attention; it is not a valid ticket right now." }],
  whole_journey: { title: "[Demo] Dehradun to Bengaluru", start: day(6), end: day(12), location: "Dehradun", details: "1 confirmed leg", google_url: "https://calendar.google.com/calendar/render?action=TEMPLATE&text=Whole" },
};

async function mockApi(page: Page, opts: { journeys?: unknown[] } = {}) {
  await page.route(/\/api\/v1\//, async (route) => {
    const url = new URL(route.request().url());
    const p = url.pathname.replace("/api/v1", "");
    const m = route.request().method();
    const json = (body: unknown, status = 200) => route.fulfill({ status, contentType: "application/json", body: JSON.stringify(body) });
    if (p === "/healthz") return json({ status: "ok" });
    if (p === "/sessions" && m === "POST") return json({ session_id: SID, token: "t", demo_mode: true, auth: "token" }, 201);
    if (p === "/sessions/me") return json({ session_id: SID, demo_mode: true, preferences: {}, auth: "token" });
    if (p === "/notifications") return json({ items: [], unread: 0 });
    if (p.startsWith("/locations/")) return json(cities[decodeURIComponent(p.slice(11))] ?? {}, cities[decodeURIComponent(p.slice(11))] ? 200 : 404);
    if (p === "/journeys") return json(opts.journeys ?? [
      { id: J1, title: journey.title, status: journey.status, is_demo: true, start_at: journey.start_at, end_at: journey.end_at, passengers: 1, parent_journey_id: null, created_at: journey.created_at },
    ]);
    if (p === `/journeys/${J1}`) return json(journey);
    if (p === `/journeys/${J1}/events`) {
      const after = Number(url.searchParams.get("after") ?? 0);
      const evs = events.events.filter((e) => e.id > after);
      return json({ events: evs, next_after: evs.length ? evs[evs.length - 1]!.id : after });
    }
    if (p === `/journeys/${J1}/calendar`) return json(calendar);
    if (p === `/recovery/${CASE}`) return json(recovery);
    if (p === "/demo/scenarios") return json([
      { id: "s1", title: "A flight is cancelled after booking", description: "Books a train and a flight, then the airline cancels the flight.", origin_id: "city:dehradun", destination_id: "city:bengaluru" },
      { id: "s2", title: "A bus sells out while booking", description: "The second leg sells out mid-booking and recovery opens.", origin_id: "city:delhi", destination_id: "city:jaipur" },
    ]);
    return json({ error: { code: "NOT_FOUND", message: "Not mocked", request_id: "e2e-req-1" } }, 404);
  });
}

const VPS = [{ name: "desktop", width: 1440, height: 900 }, { name: "mobile", width: 390, height: 844 }];
const shot = (page: Page, name: string) => page.screenshot({ path: `test-results/showcase/${name}.png`, fullPage: true });

for (const vp of VPS) {
  test(`journeys list and booking workspace (${vp.name})`, async ({ page }) => {
    await page.setViewportSize(vp);
    await mockApi(page);
    await page.goto("/journeys");
    await expect(page.getByRole("heading", { level: 1, name: "My journeys" })).toBeVisible();
    await shot(page, `10-journeys-${vp.name}`);
    await page.getByRole("link", { name: /Dehradun to Bengaluru/ }).click();
    await expect(page.getByRole("heading", { level: 1, name: "Dehradun to Bengaluru" })).toBeVisible();
    await expect(page.getByRole("alert").filter({ hasText: "needs attention" })).toBeVisible();
    await expect(page.getByText(/Progress is by scheduled times/)).toBeVisible();
    await expect(page.getByRole("list", { name: "Journey history" })).toContainText("Leg disrupted");
    await expect(page.getByText("SIM-101", { exact: true })).toBeVisible();
    await page.waitForTimeout(800);
    await shot(page, `11-journey-${vp.name}`);
    // Demo trip preview (D-030): simulated clock, labelled, client-only
    await page.getByRole("button", { name: /Simulate live tracking \(demo\)/ }).click();
    const preview = page.locator("section[data-sim]").filter({ hasText: "Trip preview" });
    await expect(preview.locator('[data-provenance="SIMULATED"]')).toBeVisible();
    await page.getByRole("button", { name: "Pause" }).click();
    const slider = preview.getByRole("slider", { name: "Simulated time" });
    await slider.focus();
    for (let i = 0; i < 4; i++) await page.keyboard.press("PageUp");
    await expect(page.getByText(/\(simulated\)/).first()).toBeVisible();
    await preview.getByRole("radio", { name: "60 min late" }).or(preview.getByRole("button", { name: "60 min late" })).first().click();
    await shot(page, `11b-journey-sim-${vp.name}`);
    // Arrival dialog (D-031): opens once when the simulated clock passes the last arrival
    await slider.focus();
    await page.keyboard.press("End");
    const dialog = page.getByRole("dialog", { name: "Welcome to Bengaluru!" });
    await expect(dialog).toBeVisible();
    await expect(dialog.locator('[data-provenance="SIMULATED"]')).toBeVisible();
    await expect(dialog).toContainText("Dehradun → Bengaluru");
    await expect(dialog.getByRole("button", { name: "Plan the return trip" })).toBeVisible();
    await page.waitForTimeout(500);
    await shot(page, `11c-journey-arrival-${vp.name}`);
    await dialog.getByRole("button", { name: "Close" }).first().click();
    await expect(dialog).toBeHidden();
    await slider.focus();
    await page.keyboard.press("Home");
    await page.keyboard.press("End");
    await page.waitForTimeout(300);
    await expect(page.getByRole("dialog")).toHaveCount(0); // once per journey
    await preview.getByRole("button", { name: "End preview" }).click();
    await expect(page.getByRole("button", { name: /Simulate live tracking \(demo\)/ })).toBeVisible();
  });

  test(`recovery options and approval wording (${vp.name})`, async ({ page }) => {
    await page.setViewportSize(vp);
    await mockApi(page);
    await page.goto(`/recovery/${CASE}`);
    await expect(page.getByRole("heading", { level: 1 })).toContainText("another way");
    await expect(page.getByText(/The operator disrupted leg 2/)).toBeVisible();
    await expect(page.getByRole("list", { name: "Recovery options" }).getByRole("article")).toHaveCount(2);
    await expect(page.getByRole("button", { name: "Review this option" })).toBeVisible();
    await page.waitForTimeout(600);
    await shot(page, `12-recovery-${vp.name}`);
  });

  test(`about, demo centre with confirm, not found (${vp.name})`, async ({ page }) => {
    await page.setViewportSize(vp);
    await mockApi(page);
    await page.goto("/about");
    await expect(page.getByRole("heading", { level: 1 })).toContainText("shows its working");
    await shot(page, `13-about-${vp.name}`);
    await page.goto("/demo");
    await expect(page.getByRole("heading", { level: 2, name: "A flight is cancelled after booking" })).toBeVisible();
    await page.getByRole("button", { name: "Delete my demo journeys…" }).click();
    await expect(page.getByRole("group", { name: "Confirm deletion" })).toBeVisible();
    await page.getByRole("button", { name: "Keep them" }).click();
    await expect(page.getByRole("group", { name: "Confirm deletion" })).toHaveCount(0);
    await shot(page, `14-demo-${vp.name}`);
    await page.goto("/no-such-page");
    await expect(page.getByRole("heading", { level: 1 })).toContainText("doesn’t go anywhere");
  });
}

test("journeys empty state invites a search", async ({ page }) => {
  await mockApi(page, { journeys: [] });
  await page.goto("/journeys");
  await expect(page.getByText("No journeys yet")).toBeVisible();
  await expect(page.getByRole("link", { name: "Plan a journey" })).toBeVisible();
});
