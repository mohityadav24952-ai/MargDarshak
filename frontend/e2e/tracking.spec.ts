import { expect, test, type Page, type Request } from "@playwright/test";

/** Live tracking and calendar (D-027) with a mocked API (no backend). All journey data below is TEST FIXTURE
 * data shaped like the OpenAPI schemas; times are relative to the real clock so a leg is underway. The phone
 * position is Playwright's emulated geolocation, with distinctive decimals so any leak would be visible. */

const SID = "00000000-0000-4000-8000-000000000001";
const J = "00000000-0000-4000-8000-0000000000e1";
const NOW = Date.now();
const H = 3_600_000;
const iso = (ms: number) => new Date(ms).toISOString();
const PHONE = { latitude: 27.0123, longitude: 75.9456 }; // about 15 km out of Jaipur towards Delhi

const places: Record<string, unknown> = {
  "stn:JP": { id: "stn:JP", kind: "station", name: "Jaipur Junction", city_name: "Jaipur", lat: 26.9196, lon: 75.7878, members: [] },
  "stn:NDLS": { id: "stn:NDLS", kind: "station", name: "New Delhi", city_name: "New Delhi", lat: 28.6431, lon: 77.2197, members: [] },
  "apt:DEL": { id: "apt:DEL", kind: "airport", name: "Delhi Airport", city_name: "New Delhi", lat: 28.5562, lon: 77.1, members: [] },
  "apt:BLR": { id: "apt:BLR", kind: "airport", name: "Bengaluru Airport", city_name: "Bengaluru", lat: 13.1986, lon: 77.7066, members: [] },
};
const tag = (label: string) => ({ label, source: "fixture" });
const prov = { schedule: tag("STATIC"), price: tag("UNAVAILABLE"), availability: tag("UNAVAILABLE"), booking: tag("HANDOFF") };

function leg(seq: number, mode: string, from: string, to: string, dep: number, arr: number, status: string, ref: string | null) {
  return {
    id: `leg-${seq}`, seq, kind: "transport", mode, status, booking_mode: "HANDOFF", offer_provider_id: "fixture",
    service_name: mode === "TRAIN" ? "12015 Ajmer Shatabdi" : "IndiGo 6E2131", from_location_id: from, to_location_id: to,
    from_city: mode === "TRAIN" ? "city:jaipur" : "city:delhi", to_city: mode === "TRAIN" ? "city:delhi" : "city:bengaluru",
    depart_at: iso(dep), arrive_at: iso(arr), price_min_minor: null, price_max_minor: null, provenance: prov,
    handoff_url: mode === "FLIGHT" ? "https://example.test/manage" : null, is_active: true, replaced_by_leg_id: null,
    is_simulated: false, version: 2, actions: [],
    active_booking: ref
      ? { id: `b-${seq}`, status: "CONFIRMED", supplier_ref: ref, amount_minor: null, attempt_no: 1, confirmation_source: "USER_REPORTED",
          is_demo_booking: false, executor_provider_id: null, confirmed_at: iso(NOW - 24 * H), cancelled_at: null, price_basis: {} }
      : null,
  };
}

function journey(legs: ReturnType<typeof leg>[]) {
  return {
    id: J, is_demo: false, title: "Jaipur to Bengaluru", status: "IN_PROGRESS", version: 4, origin_id: "city:jaipur",
    destination_id: "city:bengaluru", start_at: legs[0]!.depart_at, end_at: legs[legs.length - 1]!.arrive_at, passengers: 1,
    parent_journey_id: null, source_option_id: "opt-1", created_at: iso(NOW - 48 * H), travellers_complete: true,
    travellers: [{ idx: 0, traveller_type: "adult", has_name: true }], active_saga: null, open_recovery_case_id: null,
    pending_approvals: [], can_book_all: false, legs,
    dependencies: legs.length > 1 ? [{ upstream: "leg-1", downstream: "leg-2", kind: "CONNECTION", min_buffer_min: 60, margin_min: 30 }] : [],
  };
}

// Train underway (1 h of 4.5 h); flight leaves 90 min after the scheduled train arrival, not yet confirmed.
const trainTrip = journey([
  leg(1, "TRAIN", "stn:JP", "stn:NDLS", NOW - H, NOW + 3.5 * H, "CONFIRMED", "PNR4412"),
  leg(2, "FLIGHT", "apt:DEL", "apt:BLR", NOW + 5 * H, NOW + 7.75 * H, "AWAITING_EXTERNAL_CONFIRMATION", null),
]);
// Flight in the air.
const flightTrip = journey([leg(1, "FLIGHT", "apt:DEL", "apt:BLR", NOW - 0.5 * H, NOW + 2.25 * H, "CONFIRMED", "6EABCD")]);

const calendar = {
  journey_id: J, is_demo: false, all_confirmed: false, reminder_choices: [15, 30, 60, 120, 180, 360, 1440, 2880], default_reminders: [180, 1440],
  events: [{
    leg_id: "leg-1", seq: 1, mode: "TRAIN", title: "Train 12015 Ajmer Shatabdi: Jaipur to Delhi", start: trainTrip.legs[0]!.depart_at,
    end: trainTrip.legs[0]!.arrive_at, location: "Jaipur Junction (JP)", details: "Booking: booked by you on the provider's site, reference PNR4412",
    overnight: false, is_demo_booking: false, booking_ref: "PNR4412",
    google_url: "https://calendar.google.com/calendar/render?action=TEMPLATE&text=Train",
  }],
  left_out: [{ leg_id: "leg-2", seq: 2, title: "IndiGo 6E2131, Delhi to Bengaluru", reason: "Not confirmed yet: after booking on the provider's site, mark it booked with its reference." }],
  whole_journey: { title: "Jaipur to Bengaluru", start: trainTrip.legs[0]!.depart_at, end: trainTrip.legs[0]!.arrive_at, location: "Jaipur Junction (JP)", details: "1 confirmed leg", google_url: "https://calendar.google.com/calendar/render?action=TEMPLATE&text=Whole" },
};

type Opts = { trip: unknown; flight?: unknown; requests?: Request[] };
async function mockApi(page: Page, o: Opts) {
  if (o.requests) page.on("request", (r) => o.requests!.push(r));
  await page.route(/\/api\/v1\//, async (route) => {
    const url = new URL(route.request().url());
    const p = url.pathname.replace("/api/v1", "");
    const json = (body: unknown, status = 200) => route.fulfill({ status, contentType: "application/json", body: JSON.stringify(body) });
    if (p === "/healthz") return json({ status: "ok" });
    if (p === "/sessions" && route.request().method() === "POST") return json({ session_id: SID, token: "t", demo_mode: false, auth: "token" }, 201);
    if (p === "/sessions/me") return json({ session_id: SID, demo_mode: false, preferences: {}, auth: "token" });
    if (p === "/notifications") return json({ items: [], unread: 0 });
    if (p.startsWith("/locations/")) {
      const hit = places[decodeURIComponent(p.slice(11))];
      return json(hit ?? {}, hit ? 200 : 404);
    }
    if (p === `/journeys/${J}`) return json(o.trip);
    if (p === `/journeys/${J}/events`) return json({ events: [], next_after: 0 });
    if (p === `/journeys/${J}/calendar`) return json(calendar);
    if (p.endsWith("/flight-position")) return json(o.flight ?? {});
    return json({ error: { code: "NOT_FOUND", message: "Not mocked", request_id: "e2e" } }, 404);
  });
}

test("phone location: opt-in, labelled as the phone, estimates a risky connection, never leaves the browser", async ({ page, context }) => {
  const requests: Request[] = [];
  await context.grantPermissions(["geolocation"]);
  await context.setGeolocation({ ...PHONE, accuracy: 25 });
  await mockApi(page, { trip: trainTrip, requests });
  await page.goto(`/journeys/${J}`);

  const block = page.getByRole("region", { name: "Your phone’s location" });
  await expect(block).toContainText("not where the train is");
  await block.getByRole("button", { name: "Share my location" }).click();
  await expect(block).toContainText("(straight line) from New Delhi");
  await expect(block).toContainText("Accurate to about");
  await expect(block.locator('[data-provenance="ESTIMATED"]')).toBeVisible();
  await expect(block.getByRole("alert")).toContainText("connection to IndiGo 6E2131");
  await expect(block.getByRole("alert")).toContainText("the plan needs 60 min");
  await expect(page.getByRole("img", { name: "Your phone’s location" })).toBeVisible();
  await block.scrollIntoViewIfNeeded();
  await page.screenshot({ path: "test-results/showcase/20-phone-tracking.png", fullPage: true });

  // Privacy: the coordinates never appear in any request the page makes.
  for (const r of requests) {
    const blob = `${r.url()} ${r.postData() ?? ""}`;
    expect(blob).not.toContain("27.0123");
    expect(blob).not.toContain("75.9456");
  }

  await block.getByRole("button", { name: "Stop sharing" }).click();
  await expect(block.getByRole("button", { name: "Share my location" })).toBeVisible();
  await expect(page.getByRole("img", { name: "Your phone’s location" })).toHaveCount(0);
});

test("phone location: a denied permission explains how to allow it", async ({ page, context }) => {
  await context.clearPermissions();
  await mockApi(page, { trip: trainTrip });
  await page.addInitScript(() => {
    const denied = { code: 1, PERMISSION_DENIED: 1, POSITION_UNAVAILABLE: 2, TIMEOUT: 3, message: "denied" };
    Object.defineProperty(navigator, "geolocation", {
      value: { watchPosition: (_ok: unknown, err: (e: unknown) => void) => { setTimeout(() => err(denied), 10); return 1; }, clearWatch: () => {} },
    });
  });
  await page.goto(`/journeys/${J}`);
  const block = page.getByRole("region", { name: "Your phone’s location" });
  await block.getByRole("button", { name: "Share my location" }).click();
  await expect(block).toContainText("Location permission is blocked for this site");
});

test("flight: a matched aircraft shows LIVE with source and last report, and appears on the map", async ({ page }) => {
  await mockApi(page, {
    trip: flightTrip,
    flight: {
      leg_id: "leg-1", status: "live", flight_number: "6E2131", callsign: "IGO2131",
      position: { lat: 24.1, lon: 77.4, altitude_m: 10980, ground_speed_kmh: 833, track_deg: 170, on_ground: false },
      last_contact: iso(Date.now() - 20_000), checked_at: iso(Date.now()), next_check_s: 60,
      provenance: { label: "LIVE", source: "opensky", fetched_at: iso(Date.now()), note: "ADS-B position of callsign IGO2131" },
      note: "Aircraft position from The OpenSky Network.", attribution: "The OpenSky Network, https://opensky-network.org",
    },
  });
  await page.goto(`/journeys/${J}`);
  const block = page.getByRole("region", { name: "Aircraft position" });
  await expect(block.locator('[data-provenance="LIVE"]')).toBeVisible();
  await expect(block).toContainText("callsign IGO2131");
  await expect(block).toContainText("Last report");
  await expect(block).toContainText("The OpenSky Network");
  await expect(page.getByRole("img", { name: /IGO2131: live aircraft position/ })).toBeVisible();
  await page.screenshot({ path: "test-results/showcase/21-flight-live.png", fullPage: true });
});

test("flight: no reliable match is said plainly and nothing is drawn", async ({ page }) => {
  await mockApi(page, {
    trip: flightTrip,
    flight: {
      leg_id: "leg-1", status: "not_matched", flight_number: "6E2131", callsign: "IGO2131", position: null, last_contact: null,
      checked_at: iso(Date.now()), next_check_s: 60, provenance: { label: "UNAVAILABLE", source: "opensky" },
      note: "Not shown: no aircraft with this callsign is reporting on the route right now.", attribution: "The OpenSky Network",
    },
  });
  await page.goto(`/journeys/${J}`);
  const block = page.getByRole("region", { name: "Aircraft position" });
  await expect(block.locator('[data-provenance="UNAVAILABLE"]')).toBeVisible();
  await expect(block).toContainText("no aircraft with this callsign");
  await expect(page.getByRole("img", { name: /live aircraft position/ })).toHaveCount(0);
});

test("calendar: only confirmed tickets are offered; unconfirmed legs say why", async ({ page }) => {
  await mockApi(page, { trip: trainTrip });
  await page.goto(`/journeys/${J}`);
  const cal = page.getByRole("region", { name: "Add tickets to your calendar" });
  await expect(cal.getByRole("link", { name: "Add whole journey to Google Calendar" })).toHaveAttribute("href", /calendar\.google\.com/);
  const legs = cal.getByRole("list", { name: "Confirmed legs" }).getByRole("listitem");
  await expect(legs).toHaveCount(1);
  await expect(legs.first()).toContainText("Reference PNR4412");
  await expect(cal.getByRole("link", { name: "Google Calendar", exact: true })).toHaveAttribute("target", "_blank");
  await cal.getByText("Not added yet (1)").click();
  await expect(cal).toContainText("mark it booked with its reference");
  // Reminders: at most three.
  await cal.getByLabel("15 min before").check();
  await expect(cal.getByLabel("30 min before")).toBeDisabled();
});
