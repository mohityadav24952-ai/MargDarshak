import { expect, test } from "@playwright/test";
import { readFileSync } from "node:fs";
import { join } from "node:path";

// D-024: the home page now uses the SVG Rahii slot, so the 3D companion path is no longer mounted anywhere.
// Kept (skipped) until the user approves removing the 3D/multi-companion code; delete with that code.
test.skip(true, "3D companion retired by D-024; pending approved removal");

/** Proves the 3D companion path with a real rigged, animated GLB (CC0 test model, not a mascot): lazy load,
 * WebGL render, clip mapping, one-shot wave → idle hand-back, crossfade to a new state, SVG fallback on a
 * broken file, and no 3D under reduced motion. API calls are mocked; no backend needed. */

const GLB = readFileSync(join(__dirname, "fixtures", "models", "RobotExpressive.glb"));
const manifest = (glb: string) => ({
  rahii: { glb, scale: 1, clips: {} }, panda: { glb, scale: 1, clips: {} }, meowchu: { glb, scale: 1, clips: {} },
});

async function mock(page: import("@playwright/test").Page, glbPath = "/mascots/test-robot.glb") {
  await page.route("**/mascots/manifest.json", (r) => r.fulfill({ contentType: "application/json", body: JSON.stringify(manifest(glbPath)) }));
  await page.route("**/mascots/test-robot.glb", (r) => r.fulfill({ contentType: "model/gltf-binary", body: GLB }));
  await page.route("**/mascots/broken.glb", (r) => r.fulfill({ contentType: "model/gltf-binary", body: "not a glb" }));
  await page.route(/\/api\/v1\//, (r) => {
    const p = new URL(r.request().url()).pathname;
    const body =
      p.endsWith("/sessions") ? { session_id: "00000000-0000-4000-8000-000000000001", token: "t", demo_mode: true, auth: "token" }
      : p.endsWith("/sessions/me") ? { session_id: "00000000-0000-4000-8000-000000000001", demo_mode: true, preferences: {}, auth: "token" }
      : p.endsWith("/notifications") ? { items: [], unread: 0 }
      : p.endsWith("/locations/search") ? { items: [] }
      : { status: "ok" };
    return r.fulfill({ status: p.endsWith("/sessions") ? 201 : 200, contentType: "application/json", body: JSON.stringify(body) });
  });
}

test("GLB companion loads, renders WebGL, waves once then idles", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  await mock(page);
  await page.goto("/");
  const c3d = page.locator("[data-companion-3d]").first();
  await expect(c3d).toHaveAttribute("data-companion-3d", "ready", { timeout: 30_000 });
  await expect(c3d.locator("canvas")).toHaveCount(1);
  // Greeting wave is a one-shot clip; when it finishes the mixer hands back to the state's looping clip.
  await expect(c3d).toHaveAttribute("data-clip", /Wave|Idle/);
  await expect(c3d).toHaveAttribute("data-clip", "Idle", { timeout: 15_000 });
  await page.waitForTimeout(500);
  await c3d.screenshot({ path: "test-results/showcase/07-companion-3d-test-model.png" });
  expect(await page.locator("canvas").count()).toBe(1); // one WebGL canvas per screen
  expect(errors).toEqual([]);
});

test("a broken GLB falls back to the SVG companion", async ({ page }) => {
  await mock(page, "/mascots/broken.glb");
  await page.goto("/");
  await expect(page.locator("[data-companion]").first()).toBeVisible();
  await expect(page.locator("[data-companion-3d]")).toHaveCount(0, { timeout: 15_000 });
  await expect(page.locator("canvas")).toHaveCount(0);
});

test("reduced motion never loads the 3D model", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  let fetched = false;
  await mock(page);
  page.on("request", (r) => { if (r.url().includes("test-robot.glb")) fetched = true; });
  await page.goto("/");
  await expect(page.locator("[data-companion]").first()).toBeVisible();
  await page.waitForTimeout(2000);
  expect(fetched).toBe(false);
  await expect(page.locator("canvas")).toHaveCount(0);
});
